from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from apps.accounts.models import User


# A customer's row may leave email and full name unset; the dashboard still
# requires both when staff create or edit an account there.
class UserCreationForm(AdminUserCreationForm[User]):
    class Meta:
        model = User
        fields = ("email", "full_name")

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.fields["full_name"].required = True


class UserUpdateForm(UserChangeForm[User]):
    class Meta:
        model = User
        fields = ("email", "full_name", "password", "is_active", "is_superuser")

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.fields["full_name"].required = True
