from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import User
from .services import candidates_for, enroll, questions_for, submit


class CandidateSerializer(serializers.ModelSerializer):
    answers = serializers.JSONField(source="submission.answers")
    code = serializers.CharField(source="submission.code")

    class Meta:
        model = User
        fields = ("id", "first_name", "age", "code", "answers")


class StrictBoolean(serializers.BooleanField):
    def to_internal_value(self, data):
        if type(data) is not bool:
            self.fail("invalid", input=data)
        return data


class SubmissionSerializer(serializers.Serializer):
    answers = serializers.DictField(child=StrictBoolean(), allow_empty=False)


@api_view(["GET"])
def profile(request):
    user = request.user
    data = {"role": user.role, "name": user.first_name, "kingdom": str(user.kingdom)}
    if user.role == User.Role.SUBJECT:
        data["king"] = str(user.king) if user.king else None
        data["submitted"] = hasattr(user, "submission")
        if not data["submitted"]:
            data["questions"] = list(questions_for(user).values("id", "text"))
    return Response(data)


@api_view(["POST"])
def trial(request):
    payload = SubmissionSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    try:
        submit(request.user, payload.validated_data["answers"])
    except ValidationError as error:
        return Response({"detail": error.messages[0]}, status=400)
    return Response({"submitted": True}, status=201)


@api_view(["GET"])
def candidates(request, pk=None):
    rows = candidates_for(request.user)
    if pk is not None:
        return Response(CandidateSerializer(get_object_or_404(rows, pk=pk)).data)
    return Response(CandidateSerializer(rows, many=True).data)


@api_view(["POST"])
def enrollment(request, pk):
    try:
        candidate = enroll(request.user, pk)
    except ValidationError as error:
        return Response({"detail": error.messages[0]}, status=409)
    return Response({"enrolled": candidate.pk})
