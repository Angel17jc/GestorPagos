from django.contrib.admin.apps import AdminConfig as AdminConfigBase


class AdminConfig(AdminConfigBase):
    default_site = "config.admin.SitioAdmin"
