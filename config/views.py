from django.http import JsonResponse


def health_check(request):
    """Проверка живости приложения для Docker и CI/CD."""
    return JsonResponse({"status": "ok"})
