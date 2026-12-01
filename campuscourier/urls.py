from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static


handler403 = "campuscourier.views.handler403"
handler404 = "campuscourier.views.handler404"
handler500 = "campuscourier.views.handler500"


urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("deliveries/", include("deliveries.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
