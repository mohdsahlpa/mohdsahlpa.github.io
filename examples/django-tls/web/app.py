from django.core.wsgi import get_wsgi_application
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.urls import path
from django.views.decorators.http import require_http_methods

application = get_wsgi_application()

from notes.models import Note


@require_http_methods(["GET", "POST"])
def index(request):
    if request.method == "POST":
        text = request.POST.get("text", "").strip()
        if not 1 <= len(text) <= 120:
            return HttpResponseBadRequest("Write between 1 and 120 characters.")
        Note.objects.create(text=text)
        return redirect("/")
    return render(request, "notes.html", {
        "notes": Note.objects.order_by("-id")[:20],
        "scheme": request.scheme,
    })


urlpatterns = [path("", index)]
