from django import forms

class WebsiteCrawlForm(forms.Form):
    url = forms.URLField(label="Website URL", required=True)
    max_pages = forms.IntegerField(label="Maximum pages", required=False, min_value=1, initial=200)
    same_domain_only = forms.BooleanField(label="Same domain only", required=False, initial=True)

class SearchForm(forms.Form):
    q = forms.CharField(label="Search", required=True, min_length=1, max_length=200)
    size = forms.IntegerField(label="Size", required=False, min_value=1, max_value=50, initial=10)
