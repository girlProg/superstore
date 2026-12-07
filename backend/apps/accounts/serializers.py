from typing import Any

from rest_framework import serializers


class SessionSerializer(serializers.Serializer[Any]):
    is_staff = serializers.BooleanField()
    csrf_token = serializers.CharField()
