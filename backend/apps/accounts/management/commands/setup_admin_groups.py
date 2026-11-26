from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError

GROUP_PERMISSIONS = {
    "Provider Verification Staff": [
        "marketplace.verify_provider",
        "marketplace.view_providerprofile",
        "marketplace.view_credential",
    ],
    "Operations Staff": [
        "accounts.view_user",
        "accounts.manage_account_status",
        "marketplace.view_appointment",
        "marketplace.view_diagnosticbooking",
        "marketplace.view_diagnostictest",
        "marketplace.view_servicequeue",
        "marketplace.view_queueentry",
        "marketplace.view_conversation",
    ],
    "Content Moderator": [
        "marketplace.view_post",
        "marketplace.change_post",
        "marketplace.view_comment",
        "marketplace.change_comment",
        "marketplace.view_review",
        "marketplace.change_review",
        "marketplace.view_diagnosticreview",
        "marketplace.change_diagnosticreview",
        "marketplace.view_contentreport",
        "marketplace.change_contentreport",
        "marketplace.view_reaction",
        "marketplace.view_follow",
    ],
    "Advertisement Manager": [
        "marketplace.view_advertisement",
        "marketplace.add_advertisement",
        "marketplace.change_advertisement",
    ],
    "Security/Audit Reviewer": [
        "marketplace.view_auditevent",
        "marketplace.view_conversation",
        "marketplace.view_contentreport",
    ],
}


class Command(BaseCommand):
    help = "Create or update least-privilege Django Admin staff groups."

    def handle(self, *args, **options):
        for group_name, labels in GROUP_PERMISSIONS.items():
            permissions = []
            for label in labels:
                app_label, codename = label.split(".", 1)
                try:
                    permissions.append(
                        Permission.objects.get(content_type__app_label=app_label, codename=codename)
                    )
                except Permission.DoesNotExist as exc:
                    raise CommandError(
                        f"Missing permission {label}; apply migrations before setup_admin_groups."
                    ) from exc
            group, _ = Group.objects.get_or_create(name=group_name)
            group.permissions.set(permissions)
            self.stdout.write(self.style.SUCCESS(f"Configured {group_name} ({len(permissions)} permissions)"))
