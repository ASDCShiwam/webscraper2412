# web_scraper/dashboard_views.py
from django.shortcuts import render

def dashboard(request):
    return render(request, "dashboard.html")
