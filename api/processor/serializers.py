from rest_framework import serializers


class ProcessRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    message = serializers.CharField(min_length=1, max_length=2000, trim_whitespace=True)
