from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404, HttpResponse
from django.urls import include, path, re_path

from core.media import serve_media

admin.site.site_header = "SiteLog admin"


def dashboard_app(request):
    """Serve the built React dashboard (frontend/dist) for any non-API URL, so client-side routes work."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.exists():
        raise Http404("Dashboard not built. Run `npm run build` in frontend/, or use `npm run dev` locally.")
    return FileResponse(open(index, "rb"), content_type="text/html")


urlpatterns = [
    path("healthz/", lambda request: HttpResponse("ok"), name="healthz"),
    path("admin/", admin.site.urls),
    path("api/", include("core.urls")),
    path("whatsapp/", include("whatsapp.urls")),
    path("media/s/<str:token>/", serve_media, name="signed-media"),
    re_path(r"^(?!api/|admin/|whatsapp/|static/|media/|healthz/).*$", dashboard_app),
]
