from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.db import close_old_connections, connection, connections
from django.test import RequestFactory
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.exceptions import Throttled, ValidationError

from apps.accounts.models import RateLimitBucket
from apps.accounts.services import limit_auth, reset_password

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.mysql, pytest.mark.concurrency]


def require_mysql():
    if connection.vendor != "mysql":
        pytest.skip("Requires real MySQL row locks; SQLite is not concurrency evidence.")


def run_together(operation):
    barrier = Barrier(2)

    def worker(index):
        close_old_connections()
        try:
            barrier.wait(timeout=15)
            return operation(index)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker, index) for index in range(2)]
        return [future.result(timeout=30) for future in futures]


def test_password_recovery_token_has_one_concurrent_winner(user_factory):
    require_mysql()
    user = user_factory()
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)

    def reset(index):
        try:
            reset_password(uid, token, f"Concurrent!Reset{index}847")
        except ValidationError:
            return "rejected"
        return index

    results = run_together(reset)
    assert results.count("rejected") == 1
    winner = next(result for result in results if result != "rejected")
    user.refresh_from_db()
    assert user.check_password(f"Concurrent!Reset{winner}847")
    assert not default_token_generator.check_token(user, token)


def test_database_rate_limit_has_one_concurrent_winner():
    require_mysql()

    def attempt(index):
        request = RequestFactory().post("/", REMOTE_ADDR="192.0.2.10")
        try:
            limit_auth(request, "concurrent-test", limit=1)
        except Throttled:
            return "limited"
        return "accepted"

    assert sorted(run_together(attempt)) == ["accepted", "limited"]
    assert RateLimitBucket.objects.get().count == 1
