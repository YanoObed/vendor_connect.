from django.shortcuts import render, redirect
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import CustomUserCreationForm, UserUpdateForm, ProfileUpdateForm

# app_name = "VendorConnect User Management"

# Create your views here.


def register(request):
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data.get("username")
            messages.success(
                request, f"Your account has been created! You are now able to log in"
            )
            form.save()
            return redirect("login")
    else:
        form = CustomUserCreationForm()
    # context = {"app_name": app_name, "form": form}
    context = {"form": form}
    return render(request, "user_management/register.html", context=context)


def user_logout(request):
    # log the user out
    logout(request)
    # context = {"app_name": app_name}
    return render(request, "user_management/logout.html")


@login_required
def user_profile(request):
    if request.method == "POST":
        u_form = UserUpdateForm(request.POST, instance=request.user)
        p_form = ProfileUpdateForm(
            request.POST, request.FILES, instance=request.user.profile
        )
        if u_form.is_valid() and p_form.is_valid():
            u_form.save()
            p_form.save()
            messages.success(request, f"Your account has been updated!")
            return redirect("user-profile")
    else:
        u_form = UserUpdateForm(instance=request.user)
        p_form = ProfileUpdateForm(instance=request.user.profile)

        context = {"u_form": u_form, "p_form": p_form}
    return render(request, "user_management/user_profile.html", context=context)
