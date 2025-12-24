from django.urls import path
from . import views

urlpatterns = [
    path("website/", views.website_crawl, name="website_crawl"),
    path("website/start/", views.website_start, name="website_start"),
    path("website/status/", views.website_status, name="website_status"),

    path("search/", views.search_page, name="seo_search"),

    path("api/search/", views.api_search, name="seo_api_search"),
    path("api/track_click/", views.api_track_click, name="seo_track_click"),
]
