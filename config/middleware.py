POLICY = '; '.join([
    "default-src 'none'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "form-action 'self'",
    "base-uri 'none'",
    "frame-ancestors 'none'",
])


def content_security_policy(get_response):
    def middleware(request):
        response = get_response(request)
        response.headers['Content-Security-Policy'] = POLICY
        return response
    return middleware
