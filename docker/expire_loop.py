"""Single lightweight reservation expiry scheduler; no request-triggered expiry."""
import signal
import subprocess
import threading

stopped = threading.Event()
signal.signal(signal.SIGTERM, lambda *_: stopped.set())
signal.signal(signal.SIGINT, lambda *_: stopped.set())
while not stopped.is_set():
    result = subprocess.run(["python", "manage.py", "expire_reservations"], check=False)
    if result.returncode:
        print("Reservation expiry failed; inspect application logs", flush=True)
    stopped.wait(60)
