from typing import TYPE_CHECKING, Any, ClassVar

from django.core.files.storage import default_storage
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.pictures import BANNER_EDGE, LOGO_EDGE, UNREADABLE, shrink, small_copy_url
from apps.store.models import DAYS, Banner, HeaderColour, StoreSettings

if TYPE_CHECKING:
    from datetime import time

    from django.core.files.base import File


ENDS = {"opens", "closes"}


class LookSerializer(serializers.Serializer[StoreSettings]):
    header = serializers.ChoiceField(choices=HeaderColour.choices, source="header_colour")


class BankTransferSerializer(serializers.Serializer[StoreSettings]):
    bank = serializers.CharField(source="bank_name", allow_blank=True)
    account_name = serializers.CharField(source="bank_account_name", allow_blank=True)
    account_number = serializers.CharField(source="bank_account_number", allow_blank=True)


class DaySerializer(serializers.Serializer[Any]):
    opens = serializers.TimeField(format="%H:%M")
    closes = serializers.TimeField(format="%H:%M")


class WeekSerializer(serializers.Serializer[Any]):
    monday = DaySerializer()
    tuesday = DaySerializer()
    wednesday = DaySerializer()
    thursday = DaySerializer()
    friday = DaySerializer()
    saturday = DaySerializer()
    sunday = DaySerializer()


class LogoField(serializers.ImageField):
    """Read as an address on this site, whatever host the request came through."""

    def to_representation(self, value: File[Any]) -> str | None:
        return default_storage.url(value.name) if value and value.name else None


class StoreSerializer(serializers.ModelSerializer[StoreSettings]):
    logo = LogoField(allow_null=True, required=False)
    look = LookSerializer(source="*", required=False)
    opening_hours = WeekSerializer(allow_null=True, required=False)
    bank_transfer = BankTransferSerializer(source="*", required=False)

    class Meta:
        model = StoreSettings
        fields: ClassVar = [
            "name",
            "address",
            "logo",
            "look",
            "opening_hours",
            "bank_transfer",
            "similar_products",
        ]

    def validate_logo(self, logo: File[bytes] | None) -> File[bytes] | None:
        if logo is None:
            return None
        logo.seek(0)
        try:
            small = shrink(logo, LOGO_EDGE)
        except UNREADABLE as error:
            message = "This picture cannot be read. Choose another file."
            raise serializers.ValidationError(message) from error
        small.name = "logo.webp"
        return small

    def validate_opening_hours(
        self, week: dict[str, dict[str, time]] | None
    ) -> dict[str, dict[str, str]] | None:
        if week is None:
            return None
        # A partial update would otherwise let days or times go missing from the week.
        if any(set(week.get(day, {})) != ENDS for day in DAYS):
            message = "Give an opening and a closing time for every day."
            raise serializers.ValidationError(message)
        return {
            day: {end: moment.strftime("%H:%M") for end, moment in week[day].items()}
            for day in DAYS
        }


class BannerPictureField(serializers.ImageField):
    """Written as the uploaded file; read as the small copy's address."""

    @extend_schema_field({"type": "string", "nullable": True})
    def to_representation(self, value: File[Any]) -> str | None:
        edge = self.context.get("photo_edge", BANNER_EDGE)
        return small_copy_url(value, edge)  # type: ignore[arg-type]


class BannerSerializer(serializers.ModelSerializer[Banner]):
    """A promo banner (FR-11). The view gives `photo_edge` for the small copy shown."""

    picture = BannerPictureField()

    class Meta:
        model = Banner
        fields: ClassVar = ["id", "picture", "words", "starts", "ends", "position"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        starts = attrs.get("starts", getattr(self.instance, "starts", None))
        ends = attrs.get("ends", getattr(self.instance, "ends", None))
        if starts is not None and ends is not None and starts > ends:
            message = "The end date cannot be before the start date."
            raise serializers.ValidationError({"ends": message})
        return attrs
