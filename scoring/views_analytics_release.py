from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from evaluations.models import EmployeeQuestionnaire
from .models import EmployeeAnalyticsRelease
from .scoring_locks import lock_questionnaire
from .services_analytics_release import (
    get_or_create_analytics_release, get_analytics_readiness,
    release_analytics_to_employee, unrelease_analytics_to_employee,
    build_employee_analytics_report, get_swot_visibility,
    get_potential_swot, validate_swot_visibility, update_swot_visibility
)

def is_scoring_admin(user):
    return user.is_authenticated and user.is_active and str(getattr(user, "employee_number", "")) == "100607"

class AnalyticsReleaseStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def get(self, request, questionnaire_id):
        if not is_scoring_admin(request.user):
            return Response({"error": "Not authorized."}, status=403)
        questionnaire = lock_questionnaire(questionnaire_id)
        release = EmployeeAnalyticsRelease.objects.filter(
            employee_questionnaire_id=questionnaire.pk
        ).select_related("released_by").first()
        readiness = get_analytics_readiness(questionnaire)
        return Response({
            "questionnaire_id": questionnaire.pk,
            "employee_name": questionnaire.employee.full_name,
            "employee_number": questionnaire.employee.employee_number,
            "review_cycle": questionnaire.review_cycle.name,
            "is_released_to_employee": bool(release and release.is_released_to_employee),
            "released_at": release.released_at if release else None,
            "released_by": getattr(release.released_by, "full_name", None) if release else None,
            **readiness,
            "swot": get_potential_swot(questionnaire)
        })

class AnalyticsReleaseToggleView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def put(self, request, questionnaire_id):
        if not is_scoring_admin(request.user):
            return Response({"error": "Not authorized."}, status=403)
        has_release_request = "is_released_to_employee" in request.data
        release_requested = request.data.get("is_released_to_employee")
        visibility = validate_swot_visibility(request.data)
        if has_release_request and not isinstance(release_requested, bool):
            return Response({"error": "is_released_to_employee must be a boolean."}, status=400)
        if not has_release_request and not visibility:
            return Response({
                "error": "Provide a release status or at least one SWOT visibility setting."
            }, status=400)
        questionnaire = lock_questionnaire(questionnaire_id)
        result = {
            "success": True,
            "changed": False,
            "message": "SWOT visibility settings are unchanged."
        }
        if has_release_request:
            result = (
                release_analytics_to_employee(questionnaire, request.user)
                if release_requested
                else unrelease_analytics_to_employee(questionnaire, request.user)
            )
            if not result["success"]:
                return Response({
                    "error": result["message"],
                    "missing_requirements": result.get("missing_requirements", [])
                }, status=400)
        visibility_result = {
            "changed": False,
            "visibility": {}
        }
        if visibility:
            visibility_result = update_swot_visibility(questionnaire, visibility)
        release = get_or_create_analytics_release(questionnaire)
        changed = result.get("changed", False) or visibility_result["changed"]
        message = result["message"]
        if visibility_result["changed"]:
            if has_release_request:
                message = f"{message} SWOT visibility settings updated successfully."
            else:
                message = "SWOT visibility settings updated successfully."
        return Response({
            "message": message,
            "questionnaire_id": questionnaire.pk,
            "is_released_to_employee": release.is_released_to_employee,
            "released_at": release.released_at,
            "unreleased_at": release.unreleased_at,
            "changed": changed,
            "visibility_changed": visibility_result["changed"],
            **get_swot_visibility(release)
        })

class MyAnalyticsReportView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def get(self, request, questionnaire_id):
        questionnaire = get_object_or_404(
            EmployeeQuestionnaire.objects.select_for_update(),
            pk=questionnaire_id, employee=request.user
        )
        release = EmployeeAnalyticsRelease.objects.filter(
            employee_questionnaire_id=questionnaire.pk
        ).first()
        if not release or not release.is_released_to_employee:
            return Response({"error": "Analytics report has not been released yet."}, status=403)
        readiness = get_analytics_readiness(questionnaire)
        if not readiness["is_ready"]:
            return Response({
                "error": "Analytics report is temporarily unavailable because its underlying data requires revalidation.",
                "missing_requirements": readiness["missing_requirements"]
            }, status=409)
        report = build_employee_analytics_report(questionnaire)
        role_names = {
            "self": "Self", "rm": "Reporting Manager",
            "skip": "Skip-Level Manager", "peer": "Peer Reviewer"
        }
        for section in report["feedback_sections"]:
            section["role"] = role_names.get(section["role"], section["role"])
        return Response(report)