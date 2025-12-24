# project/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from accounts import views as account_views

urlpatterns = [
    path("admin/", admin.site.urls),

     # ✅ Authentication + protected dashboard
    path("", account_views.dashboard, name="dashboard"),
    path("accounts/", include("accounts.urls")),

    # ✅ PDF Scraper module
    path("pdf/", include("crawler.urls")),

    # ✅ SEO module
    path("seo/", include("seo.urls")),

    
]

# ✅ In DEBUG: serve MEDIA (uploads). Static is normally served automatically by runserver.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
