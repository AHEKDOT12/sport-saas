from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render

from dojo.services import get_default_organization_for_user


def redirect_by_role(user):
    organization = get_default_organization_for_user(user)

    if hasattr(user, 'profile'):
        if user.profile.role == 'coach':
            if organization is not None:
                return redirect(
                    'dojo:coach_dashboard',
                    organization_slug=organization.slug,
                )

        if user.profile.role == 'student':
            if organization is not None:
                return redirect(
                    'dojo:student_my_profile',
                    organization_slug=organization.slug,
                )

    if user.is_superuser:
        return redirect('/admin/')

    return redirect('dojo:index')


def login_view(request):
    if request.user.is_authenticated:
        return redirect_by_role(request.user)

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password,
        )

        if user is not None:
            login(request, user)
            return redirect_by_role(user)

        messages.error(request, 'Неверный логин или пароль.')

    return render(request, 'accounts/login.html')


def logout_view(request):
    logout(request)
    return redirect('/')
