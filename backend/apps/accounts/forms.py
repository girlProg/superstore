from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from apps.accounts.models import User


class UserCreationForm(AdminUserCreationForm[User]):
    class Meta:
        model = User
        fields = ("email", "full_name")


class UserUpdateForm(UserChangeForm[User]):
    class Meta:
        model = User
        fields = ("email", "full_name", "password", "is_active", "is_superuser")
