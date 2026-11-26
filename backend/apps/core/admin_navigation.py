"""Permission predicates used by Unfold navigation and the admin dashboard."""


def can_access_dashboard(request):
    return request.user.is_active and request.user.is_staff


def can_view_users(request):
    return request.user.has_perm("accounts.view_user")


def can_manage_users(request):
    return request.user.has_perm("accounts.manage_account_status")


def can_verify_providers(request):
    return request.user.has_perm("marketplace.verify_provider")


def can_view_operations(request):
    return request.user.has_perm("marketplace.view_appointment") or request.user.has_perm(
        "marketplace.view_diagnosticbooking"
    )


def can_moderate_content(request):
    return request.user.has_perm("marketplace.view_post") or request.user.has_perm(
        "marketplace.view_contentreport"
    )


def can_review_conversations(request):
    return request.user.has_perm("marketplace.view_conversation")


def can_manage_ads(request):
    return request.user.has_perm("marketplace.view_advertisement")


def can_view_social_metadata(request):
    return request.user.has_perm("marketplace.view_reaction") or request.user.has_perm(
        "marketplace.view_follow"
    )


def can_review_audit(request):
    return request.user.has_perm("marketplace.view_auditevent")
