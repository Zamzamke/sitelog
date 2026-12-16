"""Private media: photos and voice notes are client data, so they are never served from a public folder.

The API hands out short-lived signed links (an <img> tag can't send the API token), and this view only
serves a file when the link's signature is valid and not expired.
"""
from django.core import signing
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.urls import reverse

SALT = "sitelog.media"
MAX_AGE = 6 * 60 * 60  # links stay valid for 6 hours


def signed_media_url(file) -> str | None:
    if not file:
        return None
    return reverse("signed-media", args=[signing.dumps(file.name, salt=SALT)])


def serve_media(request, token):
    try:
        name = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature:  # also covers expired links
        raise Http404
    if not default_storage.exists(name):
        raise Http404
    response = FileResponse(default_storage.open(name, "rb"))
    response["Cache-Control"] = "private, max-age=3600"
    return response
