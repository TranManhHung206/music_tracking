"""
API Views cho ung dung AI Engine:
- POST /api/ai/persona/generate/
- GET  /api/ai/persona/latest/
- GET  /api/ai/persona/history/
- GET  /api/ai/recommendations/
"""

import logging
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework import status

from config.containment import SpotifyContainmentError, SpotifyFeatureContainmentMixin

logger = logging.getLogger(__name__)

from .models import AIMusicPersona
from .serializers import (
    AIMusicPersonaSerializer,
    GeneratePersonaRequestSerializer,
    MusicFactsResponseSerializer,
    CodebaseQueryRequestSerializer,
    CodebaseQueryResponseSerializer,
    AssistantQueryRequestSerializer,
    AssistantSessionClearSerializer,
)
from .services import (
    generate_and_save_persona,
    get_song_recommendations,
    get_or_generate_music_facts,
    get_rag_service,
    get_assistant_service,
)
from .services.assistant.session_store import clear_session
from .services.rag.retrieval.cascade import PipelineMode

from django.core.cache import cache

class PersonaGenerateView(SpotifyFeatureContainmentMixin, APIView):
    """API kich hoat tien trinh AI phan tich tam ly va ca tinh am nhac cua nguoi dung."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        # Anti-spam cooldown theo cau hinh (mac dinh 15 giay, dat 0 trong .env neu tat)
        cooldown_seconds = max(0, int(getattr(settings, 'AI_USER_COOLDOWN_SECONDS', 15) or 0))
        if cooldown_seconds > 0:
            cooldown_key = f"user_persona_cooldown:{request.user.id}"
            if cache.get(cooldown_key):
                latest = AIMusicPersona.objects.filter(user=request.user).first()
                if latest:
                    return Response(AIMusicPersonaSerializer(latest).data, status=status.HTTP_200_OK)
            cache.set(cooldown_key, True, timeout=cooldown_seconds)

        serializer = GeneratePersonaRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        period_type = serializer.validated_data.get('period_type', 'monthly')

        persona_obj = generate_and_save_persona(request.user, period_type=period_type)
        response_serializer = AIMusicPersonaSerializer(persona_obj)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

class PersonaLatestView(SpotifyFeatureContainmentMixin, APIView):
    """API lay bao cao AI Music Persona moi nhat cua nguoi dung (chi doc du lieu san co, khong tu dong goi AI)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        period_type = request.query_params.get('period_type')
        qs = AIMusicPersona.objects.filter(user=request.user)
        if period_type:
            qs = qs.filter(period_type=period_type)

        latest_persona = qs.first()
        if not latest_persona:
            # Tra ve JSON rong de giao dien hien thi the moi goi nguoi dung bam nut thu cong
            return Response({}, status=status.HTTP_200_OK)

        serializer = AIMusicPersonaSerializer(latest_persona)
        return Response(serializer.data, status=status.HTTP_200_OK)

class PersonaHistoryView(SpotifyFeatureContainmentMixin, APIView):
    """API lay danh sach lich su cac bao cao Persona da tao."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        personas = AIMusicPersona.objects.filter(user=request.user)[:20]
        serializer = AIMusicPersonaSerializer(personas, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class SongRecommendationsView(SpotifyFeatureContainmentMixin, APIView):
    """API goi y bai hat co dac tinh am thanh tuong dong bang thuat toan KNN."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        track_id = request.query_params.get('track_id') or request.query_params.get('spotify_id')
        if not track_id:
            return Response(
                {"error": "Vui long truyen tham so track_id hoac spotify_id"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            top_k = min(max(int(request.query_params.get('top_k', 5)), 1), 20)
        except ValueError:
            top_k = 5

        try:
            result = get_song_recommendations(track_id, top_k=top_k)
            return Response(result, status=status.HTTP_200_OK)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_404_NOT_FOUND)

class MusicFactsView(SpotifyFeatureContainmentMixin, APIView):
    """API lay danh sach su that am nhac do Aura Music Detective Agent truy vet."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        period = request.query_params.get('period', 'week')
        force_refresh_str = request.query_params.get('refresh', 'false').lower()
        force_refresh = force_refresh_str in ['true', '1', 'yes']
        trigger_str = request.query_params.get('trigger', 'false').lower()
        manual_trigger = trigger_str in ['true', '1', 'yes'] or force_refresh

        result = get_or_generate_music_facts(
            user=request.user,
            period_key=period,
            force_refresh=force_refresh,
            allow_ai_generation=manual_trigger,
        )
        serializer = MusicFactsResponseSerializer(result)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CodebaseQueryView(SpotifyFeatureContainmentMixin, APIView):
    """API hoi dap thong tin codebase va tai lieu du an qua he thong RAG."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CodebaseQueryRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        query_text = serializer.validated_data['query']
        mode_str = serializer.validated_data.get('mode', 'full_cascade')
        top_k = serializer.validated_data.get('top_k', 5)
        use_cache = serializer.validated_data.get('use_cache', True)

        try:
            mode_enum = PipelineMode(mode_str)
        except ValueError:
            mode_enum = PipelineMode.FULL_CASCADE

        rag_service = get_rag_service()
        response_obj = rag_service.query(
            query_text=query_text,
            mode=mode_enum,
            final_k=top_k,
            use_cache=use_cache,
        )

        res_serializer = CodebaseQueryResponseSerializer(response_obj.model_dump())
        return Response(res_serializer.data, status=status.HTTP_200_OK)


class CodebaseIndexView(SpotifyFeatureContainmentMixin, APIView):
    """API quan tri danh chi muc (re-index) toan bo ma nguon va tai lieu (chi danh cho Admin/Staff)."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def post(self, request):
        rag_service = get_rag_service()
        stats = rag_service.index_codebase(force=True)
        return Response(stats, status=status.HTTP_200_OK)


class HybridAssistantQueryView(SpotifyFeatureContainmentMixin, APIView):
    """
    API tro ly hoi thoai lai MusicTrack Assistant.
    Bat buoc ap dung user=request.user, tach biet Music Insights va Website Support.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AssistantQueryRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        service = get_assistant_service()
        try:
            result = service.handle_query(
                user=request.user,
                query_text=data['query'].strip(),
                mode=data.get('mode', 'auto'),
                session_id=data.get('session_id', 'default'),
                period_context=data.get('period_context'),
                rag_mode=data.get('rag_mode', 'full_cascade'),
                top_k=data.get('top_k', 5),
                use_cache=data.get('use_cache', True),
            )
            return Response(result.model_dump(), status=status.HTTP_200_OK)
        except SpotifyContainmentError:
            raise
        except Exception as exc:
            logger.exception("HybridAssistantQueryView gặp lỗi ngoại lệ: %s", type(exc).__name__)
            return Response(
                {"error": "Máy chủ Assistant gặp sự cố khi xử lý yêu cầu. Vui lòng thử lại sau."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class HybridAssistantSessionClearView(APIView):
    """API xoa lich su hoi thoai theo phien cua chinh nguoi dung dang dang nhap."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AssistantSessionClearSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session_id = serializer.validated_data.get('session_id', 'default')
        clear_session(request.user.id, session_id)
        return Response({"status": "cleared", "session_id": session_id}, status=status.HTTP_200_OK)

    def delete(self, request):
        session_id = request.query_params.get('session_id', 'default')
        clear_session(request.user.id, session_id)
        return Response({"status": "cleared", "session_id": session_id}, status=status.HTTP_200_OK)


