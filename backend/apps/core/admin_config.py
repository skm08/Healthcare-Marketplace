from django.contrib.admin.apps import AdminConfig


class HealthcareAdminConfig(AdminConfig):
    """Use Unfold's supported AdminSite while retaining admin.site registrations."""

    default_site = "unfold.sites.UnfoldAdminSite"
