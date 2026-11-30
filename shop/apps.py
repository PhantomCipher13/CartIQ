"""
CartIQ shop app configuration.
Registered in settings.INSTALLED_APPS as 'shop'.
"""
from django.apps import AppConfig


class ShopConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shop'
    verbose_name = 'CartIQ Shop'
