"""
CartIQ root URL configuration.

Request lifecycle:
  Browser → Django URL dispatcher → View → Response

URL patterns are matched top-to-bottom; first match wins.
"""

from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static

from shop.views import ShopLoginView

urlpatterns = [
    # Django admin — provides a full CRUD interface for all registered models
    path('admin/', admin.site.urls),

    # Authentication — environment-aware login & POST-only logout
    path(
        'login/',
        ShopLoginView.as_view(),
        name='login',
    ),
    path(
        'logout/',
        auth_views.LogoutView.as_view(),
        name='logout',
    ),

    # All CartIQ app routes
    path('', include('shop.urls')),
]

# Serve media files in development (product images, etc.)
# In production, the web server (nginx/Apache) handles media files directly.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
