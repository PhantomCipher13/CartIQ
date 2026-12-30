"""
CartIQ root URL configuration.

Request lifecycle:
  Browser → Django URL dispatcher → View → Response

URL patterns are matched top-to-bottom; first match wins.
"""

from pathlib import Path
from django.contrib import admin
from django.http import HttpResponse
from django.urls import path, include
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static

from shop.views import ShopLoginView


def favicon_view(request):
    """Serve the geometric dot-matrix CartIQ favicon without 404/preview blocks."""
    ico_path = Path(settings.BASE_DIR) / 'shop' / 'static' / 'shop' / 'img' / 'favicon.ico'
    if ico_path.is_file():
        resp = HttpResponse(ico_path.read_bytes(), content_type='image/x-icon')
        resp['Cache-Control'] = 'public, max-age=86400'
        return resp
    return HttpResponse(status=204)

urlpatterns = []

if getattr(settings, 'CARTIQ_ADMIN_ENABLED', True):
    # Django admin — enabled only outside public preview
    urlpatterns.append(path('admin/', admin.site.urls))

urlpatterns += [
    path('favicon.ico', favicon_view, name='favicon'),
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
