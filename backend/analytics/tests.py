"""
Unit tests cho app analytics.
Kiem tra tinh toan thong ke ORM, chuan hoa bieu do, chuoi thoi gian don dieu va co che Caching.
"""

from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from rest_framework import status

from tracker.models import Artist, Album, Track, ListeningHistory
from analytics.services.caching import (
    build_analytics_cache_key,
    get_or_set_cached_metric,
    invalidate_user_analytics_cache,
)
from analytics.services.filters import get_time_range_bounds, get_cache_ttl_for_range

class AnalyticsBaseTestCase(APITestCase):
    """Lop co so thiet lap du lieu mau cho kiem thu Analytics."""

    def setUp(self):
        self.user = User.objects.create_user(username='analytic_user', password='password123')
        self.client.force_authenticate(user=self.user)

        self.artist1 = Artist.objects.create(spotify_id='art_1', name='Sơn Tùng M-TP')
        self.artist2 = Artist.objects.create(spotify_id='art_2', name='Đen Vâu')

        self.album1 = Album.objects.create(
            spotify_id='alb_1',
            name='Chúng Ta',
            release_date='2024-03-08',
            image_url='https://example.com/cover1.jpg',
        )

        self.track1 = Track.objects.create(
            spotify_id='trk_1',
            name='Chúng Ta Của Tương Lai',
            album=self.album1,
            duration_ms=240000,
            valence=0.8,
            energy=0.75,
            danceability=0.65,
            acousticness=0.2,
            tempo=128.0,
            features_synced=True,
        )
        self.track1.artists.add(self.artist1)

        self.track2 = Track.objects.create(
            spotify_id='trk_2',
            name='Nấu Ăn Cho Em',
            album=self.album1,
            duration_ms=180000,
            valence=0.5,
            energy=0.4,
            danceability=0.55,
            acousticness=0.8,
            tempo=95.0,
            features_synced=True,
        )
        self.track2.artists.add(self.artist2)

        # Tao lich su nghe nhac
        now = timezone.now()
        # 3 luot nghe track1
        ListeningHistory.objects.create(user=self.user, track=self.track1, played_at=now - timedelta(days=2))
        ListeningHistory.objects.create(user=self.user, track=self.track1, played_at=now - timedelta(days=5))
        ListeningHistory.objects.create(user=self.user, track=self.track1, played_at=now - timedelta(days=10))

        # 2 luot nghe track2
        ListeningHistory.objects.create(user=self.user, track=self.track2, played_at=now - timedelta(days=1))
        ListeningHistory.objects.create(user=self.user, track=self.track2, played_at=now - timedelta(days=15))

class SummaryAnalyticsTests(AnalyticsBaseTestCase):
    """Kiem thu endpoint tong quan /api/analytics/summary/."""

    def test_summary_returns_correct_aggregates(self):
        url = '/api/analytics/summary/?time_range=30d'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data['total_plays'], 5)
        self.assertEqual(data['unique_artists_count'], 2)
        self.assertEqual(data['unique_albums_count'], 1)
        expected_duration = (3 * 240000) + (2 * 180000)
        self.assertEqual(data['total_duration_ms'], expected_duration)
        self.assertAlmostEqual(data['total_hours'], round(expected_duration / 3600000, 2))

    def test_summary_filter_7d_limits_records(self):
        url = '/api/analytics/summary/?time_range=7d'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        # Trong 7 ngay co 2 luot track1 (days=2, days=5) va 1 luot track2 (days=1) = 3 luot
        self.assertEqual(data['total_plays'], 3)

class TopTracksAndArtistsTests(AnalyticsBaseTestCase):
    """Kiem thu Top Tracks va Top Artists."""

    def test_top_tracks_ordering(self):
        url = '/api/analytics/top-tracks/?time_range=30d&limit=10'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        tracks = response.json().get('tracks', [])
        self.assertEqual(len(tracks), 2)
        self.assertEqual(tracks[0]['spotify_id'], 'trk_1')
        self.assertEqual(tracks[0]['play_count'], 3)
        self.assertEqual(tracks[1]['spotify_id'], 'trk_2')
        self.assertEqual(tracks[1]['play_count'], 2)

    def test_top_artists_ordering(self):
        url = '/api/analytics/top-artists/?time_range=30d&limit=10'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        artists = response.json().get('artists', [])
        self.assertEqual(len(artists), 2)
        self.assertEqual(artists[0]['name'], 'Sơn Tùng M-TP')
        self.assertEqual(artists[0]['play_count'], 3)

class RadarAndHeatmapTests(AnalyticsBaseTestCase):
    """Kiem thu chuan hoa Radar va ma tran Heatmap."""

    def test_radar_features_normalized_bounds(self):
        url = '/api/analytics/radar/?time_range=30d'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertIn('features', data)
        self.assertGreaterEqual(len(data['features']), 4)
        for feat in data['features']:
            self.assertIn('attribute', feat)
            self.assertIn('score', feat)
            self.assertTrue(0.0 <= feat['score'] <= 1.0, f"Score out of bounds: {feat}")

    def test_heatmap_matrix_dimensions(self):
        url = '/api/analytics/heatmap/?time_range=30d'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        matrix = data.get('matrix', [])
        self.assertEqual(len(matrix), 7 * 24)
        for cell in matrix:
            self.assertTrue(1 <= cell['day_of_week'] <= 7)
            self.assertTrue(0 <= cell['hour'] <= 23)
            self.assertGreaterEqual(cell['count'], 0)

    def test_heatmap_month_calendar(self):
        url = '/api/analytics/heatmap/?time_range=month&period_type=month'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data.get('period_type'), 'month')
        self.assertIn('month_calendar', data)
        month_cal = data['month_calendar']
        self.assertIn('days', month_cal)
        self.assertTrue(28 <= len(month_cal['days']) <= 31)
        self.assertIn('total_plays', month_cal)
        self.assertIn('peak_day', month_cal)

    def test_heatmap_month_calendar_clamped_when_range_too_long(self):
        url = '/api/analytics/heatmap/?start_date=2026-01-01&end_date=2026-12-31&period_type=month'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data.get('period_type'), 'month')
        self.assertIn('month_calendar', data)
        self.assertEqual(len(data['month_calendar']['days']), 31)

    def test_heatmap_year_calendar(self):
        url = '/api/analytics/heatmap/?time_range=year&period_type=year'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data.get('period_type'), 'year')
        self.assertIn('year_calendar', data)
        year_cal = data['year_calendar']
        self.assertIn('days', year_cal)
        self.assertGreaterEqual(len(year_cal['days']), 365)
        self.assertIn('months_header', year_cal)
        self.assertIn('longest_streak', year_cal)

class BarChartRaceTests(AnalyticsBaseTestCase):
    """Kiem thu chuoi thoi gian luy ke don dieu cua Bar Chart Race."""

    def test_bar_chart_race_monotonicity(self):
        url = '/api/analytics/bar-chart-race/?time_range=1y'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        timeline = data.get('timeline', [])
        self.assertGreaterEqual(len(timeline), 2)

        # Kiem tra tinh tang don dieu cua cumulative_plays
        artist_cumulative = {}
        for frame in timeline:
            for rank_item in frame['rankings']:
                art_name = rank_item['name']
                curr_cum = rank_item['cumulative_plays']
                if art_name in artist_cumulative:
                    self.assertGreaterEqual(
                        curr_cum,
                        artist_cumulative[art_name],
                        f"Cumulative plays decreased for {art_name}"
                    )
                artist_cumulative[art_name] = curr_cum

class CachingAndSecurityTests(AnalyticsBaseTestCase):
    """Kiem thu co che Caching va bao mat quyen truy cap."""

    def test_unauthenticated_request_rejected(self):
        self.client.logout()
        response = self.client.get('/api/analytics/summary/')
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_cache_fallback_resilience(self):
        cache_key = build_analytics_cache_key(self.user.id, 'test_metric', '30d')
        ttl = get_cache_ttl_for_range('30d')
        called = {'count': 0}

        def mock_compute():
            called['count'] += 1
            return {'result': 42}

        # Lan 1: Miss -> compute
        res1 = get_or_set_cached_metric(cache_key, ttl, mock_compute)
        self.assertEqual(res1, {'result': 42})
        self.assertEqual(called['count'], 1)

        # Lan 2: Hit -> khong goi compute lai
        res2 = get_or_set_cached_metric(cache_key, ttl, mock_compute)
        self.assertEqual(res2, {'result': 42})
        self.assertEqual(called['count'], 1)

        # Invalidate cache
        invalidate_user_analytics_cache(self.user.id)

    def test_time_filters_bounds(self):
        s_dt, e_dt, key = get_time_range_bounds('7d')
        self.assertEqual(key, '7d')
        self.assertLess(s_dt, e_dt)

        s_dt, e_dt, key = get_time_range_bounds('custom', '2025-01-01', '2025-01-31')
        self.assertTrue(key.startswith('period_'))

        s_dt, e_dt, key = get_time_range_bounds(start_date_str='2026-10-01', end_date_str='2026-10-31')
        self.assertEqual(key, 'period_2026-10-01_2026-10-31')

class CalendarPeriodsTests(AnalyticsBaseTestCase):
    """Kiem thu danh sach ky lich thoi gian va pham vi khong co du lieu."""

    def test_calendar_periods_endpoint_week(self):
        url = '/api/analytics/periods/?period_type=week&limit=6'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data['period_type'], 'week')
        self.assertEqual(len(data['periods']), 6)
        # Ky dau tien bat buoc la hien tai
        self.assertTrue(data['periods'][0]['is_current'])
        # Cac ky tiep theo phai la qua khu
        for p in data['periods'][1:]:
            self.assertFalse(p['is_current'])
            self.assertLessEqual(p['start_date'], data['periods'][0]['start_date'])

    def test_calendar_periods_endpoint_month(self):
        url = '/api/analytics/periods/?period_type=month&limit=4'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data['period_type'], 'month')
        self.assertEqual(len(data['periods']), 4)
        self.assertTrue(data['periods'][0]['is_current'])
        self.assertFalse(data['periods'][1]['is_current'])

    def test_calendar_periods_endpoint_year(self):
        url = '/api/analytics/periods/?period_type=year&limit=3'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data['period_type'], 'year')
        self.assertEqual(len(data['periods']), 3)
        self.assertTrue(data['periods'][0]['is_current'])

    def test_calendar_period_empty_summary(self):
        # Truy van khoang thoi gian xa trong qua khu ma nguoi dung chua co du lieu
        url = '/api/analytics/summary/?start_date=2020-01-01&end_date=2020-01-07'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['total_plays'], 0)
        self.assertEqual(data['unique_artists_count'], 0)

    def test_calendar_periods_unauthenticated(self):
        self.client.logout()
        response = self.client.get('/api/analytics/periods/')
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

class HybridGenreClassificationTests(AnalyticsBaseTestCase):
    """Kiem thu he thong phan loai the loai am nhac lai Hybrid Genre Classifier."""

    def test_hybrid_genre_classification_logic(self):
        from analytics.services.calculations import classify_artist_genres

        # 1. Bai hat Viet Nam Acoustic / Indie
        track_acoustic = Track(name='Tự', energy=0.40, acousticness=0.85, danceability=0.45, tempo=85.0)
        genre_ac = classify_artist_genres('Thịnh Suy', 'Tự', artists=['Thịnh Suy'], track=track_acoustic)
        self.assertEqual(genre_ac, 'V-Pop')

        track_sivan = Track(name='Để Dành Khi Thức Giấc', energy=0.69, acousticness=0.85, danceability=0.49, tempo=129.0)
        genre_sivan = classify_artist_genres('SIVAN', 'Để Dành Khi Thức Giấc', artists=['SIVAN'], track=track_sivan)
        self.assertEqual(genre_sivan, 'V-Pop')

        # 2. Bai hat Viet Nam Electronic / Dance
        track_dance = Track(name='Ngẫu Hứng', energy=0.88, acousticness=0.15, danceability=0.75, tempo=130.0)
        genre_ed = classify_artist_genres('Hoaprox', 'Ngẫu Hứng', artists=['Hoaprox'], track=track_dance)
        self.assertEqual(genre_ed, 'V-Pop')

        # 3. Bai hat Quoc te EDM / Electronic
        track_edm = Track(name='Faded', energy=0.85, acousticness=0.10, danceability=0.60, tempo=126.0)
        genre_edm = classify_artist_genres('Alan Walker', 'Faded', artists=['Alan Walker'], track=track_edm)
        self.assertEqual(genre_edm, 'EDM / Electronic')

        # 4. Bai hat Quoc te Acoustic / Lo-Fi
        track_lofi = Track(name='double take', energy=0.35, acousticness=0.75, danceability=0.40, tempo=90.0)
        genre_lofi = classify_artist_genres('Dhruv', 'double take', artists=['Dhruv'], track=track_lofi)
        self.assertEqual(genre_lofi, 'Acoustic / Lo-Fi')

    def test_genre_distribution_api_endpoint(self):
        url = '/api/analytics/genres/?time_range=30d'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertIn('genres', data)
        self.assertIn('total_plays', data)
        self.assertIn('top_genre', data)
        self.assertGreater(data['total_plays'], 0)
        self.assertIsInstance(data['genres'], list)
        self.assertGreater(len(data['genres']), 0)
        for g in data['genres']:
            self.assertIn('name', g)
            self.assertIn('plays', g)
            self.assertIn('percentage', g)
            self.assertIn('color', g)
            self.assertTrue(g['color'].startswith('#'))

import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch
from django.core.management import call_command
from analytics.services import calculations

class ArtistCSVClassificationTests(APITestCase):
    """Kiem thu chuc nang xu ly file CSV phan loai nghe si va nhan New."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.orig_data_dir = calculations.DATA_DIR
        calculations.DATA_DIR = Path(self.temp_dir)
        calculations._ALL_CSV_ARTIST_NAMES.clear()
        calculations._CUSTOM_ARTISTS_LOADED = False
        calculations._LAST_CSV_MTIME = 0.0

    def tearDown(self):
        calculations.DATA_DIR = self.orig_data_dir
        calculations._ALL_CSV_ARTIST_NAMES.clear()
        calculations._CUSTOM_ARTISTS_LOADED = False
        calculations._LAST_CSV_MTIME = 0.0
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_load_custom_artist_dataset_skips_new_notes(self):
        csv_path = Path(self.temp_dir) / "test_artists.csv"
        with open(csv_path, mode="w", encoding="utf-8-sig") as f:
            f.write("spotify_name,is_vpop,notes\n")
            f.write("Confirmed VN,1.0,\n")
            f.write("Confirmed Foreign,0.0,\n")
            f.write("Pending VN,1.0,New\n")
            f.write("Pending Foreign,0.0,New\n")
            f.write("Pending CaseInsensitive,0,new\n")

        vn, foreign = calculations.load_custom_artist_dataset()

        self.assertIn("confirmed vn", vn)
        self.assertIn("confirmed foreign", foreign)
        self.assertNotIn("pending vn", vn)
        self.assertNotIn("pending foreign", foreign)
        self.assertNotIn("pending vn", foreign)
        self.assertNotIn("pending foreign", vn)
        self.assertNotIn("pending caseinsensitive", foreign)
        self.assertIn("pending foreign", calculations._ALL_CSV_ARTIST_NAMES)
        self.assertIn("confirmed vn", calculations._ALL_CSV_ARTIST_NAMES)

    def test_register_unclassified_artists_batch_and_deduplication(self):
        added = calculations.register_unclassified_artists_batch(["New Artist 1", "New Artist 2"])
        self.assertEqual(added, 2)

        csv_file = Path(self.temp_dir) / "vietnamese_artist.csv"
        self.assertTrue(csv_file.exists())

        with open(csv_file, mode="r", encoding="utf-8-sig") as f:
            content = f.read()
        self.assertIn("New Artist 1,0,New", content)
        self.assertIn("New Artist 2,0,New", content)

        # Kiem tra chong trung lap
        added_again = calculations.register_unclassified_artists_batch(["new artist 1", "New Artist 2", "New Artist 3"])
        self.assertEqual(added_again, 1)

    def test_sync_missing_artists_command(self):
        from io import StringIO
        Artist.objects.create(spotify_id="cmd_art_1", name="Command Artist Test")
        out = StringIO()
        call_command("sync_missing_artists_to_csv", stdout=out)
        output = out.getvalue()
        self.assertIn("Tong so nghe si", output)
        self.assertIn("Hoan tat dong bo", output)


class AnalyticsContainmentTests(APITestCase):
    """Kiểm thử chặn ghi CSV khi cờ chặn Spotify bật (T5, T6, T7)."""

    def setUp(self):
        """Khởi tạo thư mục tạm và dữ liệu mẫu không chạm CSV thật."""
        from django.contrib.auth.models import User
        from django.core.cache import cache

        cache.clear()
        self.temp_dir = Path(tempfile.mkdtemp()) / "nonexistent_subdir"
        self.orig_data_dir = calculations.DATA_DIR
        self.orig_csv_names = set(calculations._ALL_CSV_ARTIST_NAMES)
        self.orig_loaded = calculations._CUSTOM_ARTISTS_LOADED
        self.orig_mtime = calculations._LAST_CSV_MTIME

        calculations.DATA_DIR = self.temp_dir
        calculations._ALL_CSV_ARTIST_NAMES.clear()
        calculations._CUSTOM_ARTISTS_LOADED = False
        calculations._LAST_CSV_MTIME = 0.0

        self.user = User.objects.create_user(username="contain_ana_user", password="pw")
        self.artist = Artist.objects.create(spotify_id="ana_c_art", name="Unclassified Containment Artist")
        self.track = Track.objects.create(spotify_id="ana_c_trk", name="Containment Song", duration_ms=180000)
        self.track.artists.add(self.artist)
        ListeningHistory.objects.create(user=self.user, track=self.track, played_at=timezone.now())
        self.client.force_authenticate(user=self.user)

    def tearDown(self):
        """Khôi phục trạng thái bộ nhớ và xóa thư mục tạm."""
        calculations.DATA_DIR = self.orig_data_dir
        calculations._ALL_CSV_ARTIST_NAMES.clear()
        calculations._ALL_CSV_ARTIST_NAMES.update(self.orig_csv_names)
        calculations._CUSTOM_ARTISTS_LOADED = self.orig_loaded
        calculations._LAST_CSV_MTIME = self.orig_mtime
        shutil.rmtree(self.temp_dir.parent, ignore_errors=True)

    def test_t5_sync_missing_artists_cli_exits_without_writing_csv(self):
        """Xác nhận lệnh sync_missing_artists_to_csv thoát ngay và không tạo CSV khi cờ bật."""
        from io import StringIO
        from django.test import override_settings

        out = StringIO()
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            call_command("sync_missing_artists_to_csv", stdout=out)

        self.assertIn("tạm khóa", out.getvalue())
        self.assertFalse(self.temp_dir.exists())
        self.assertEqual(calculations._ALL_CSV_ARTIST_NAMES, set())

    def test_t6_register_unclassified_artists_batch_returns_zero_without_mutation(self):
        """Xác nhận register_unclassified_artists_batch trả 0 trước khi sửa set hay tạo thư mục."""
        from django.test import override_settings

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            added = calculations.register_unclassified_artists_batch(["Brand New Artist"])
            single = calculations.register_unclassified_artist("Another New Artist")

        self.assertEqual(added, 0)
        self.assertFalse(single)
        self.assertFalse(self.temp_dir.exists())
        self.assertEqual(calculations._ALL_CSV_ARTIST_NAMES, set())

    def test_t7_genre_api_and_auto_register_do_not_write_csv_when_contained(self):
        """Xác nhận API thể loại trả 503 và classify_artist_genres không ghi CSV tạm khi cờ bật."""
        from django.test import override_settings

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            resp = self.client.get("/api/analytics/genres/?time_range=30d")
            calculations.classify_artist_genres(
                self.artist.name,
                self.track.name,
                artists=[self.artist.name],
                track=self.track,
                auto_register=True,
            )

        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json().get("code"), "SPOTIFY_CONTAINMENT")
        self.assertFalse(self.temp_dir.exists())
        self.assertEqual(calculations._ALL_CSV_ARTIST_NAMES, set())


class Phase1AnalyticsCorrectnessTests(APITestCase):
    """Kiem thu Phase 1 cho timezone localdate, Adaptive Comparison, Radar 0.0 + provenance, CSV read-only va per-user cache."""

    def setUp(self):
        from django.contrib.auth.models import User
        from django.core.cache import cache
        cache.clear()
        self.user = User.objects.create_user(username="p1_ana_user1", password="pw")
        self.user2 = User.objects.create_user(username="p1_ana_user2", password="pw")

    def tearDown(self):
        from django.utils import timezone
        timezone.deactivate()

    def test_timezone_localdate_bounds(self):
        from unittest.mock import patch
        from datetime import datetime, timezone as dt_tz
        from zoneinfo import ZoneInfo
        from django.utils import timezone
        from analytics.services.filters import get_calendar_periods, get_time_range_bounds

        # 2026-10-04 20:00Z = 2026-10-05 03:00 (+07, Thu Hai) va 2026-10-04 16:00 (-04, Chu Nhat)
        fixed_utc_now = datetime(2026, 10, 4, 20, 0, 0, tzinfo=dt_tz.utc)

        with patch("analytics.services.filters.timezone.now", return_value=fixed_utc_now):
            timezone.activate(ZoneInfo("Asia/Ho_Chi_Minh"))
            s_vn, e_vn, key_vn = get_time_range_bounds("7d")
            periods_vn = get_calendar_periods(self.user, "week", limit=4)
            self.assertEqual(key_vn, "7d")
            self.assertEqual(timezone.localdate(e_vn).isoformat(), "2026-10-05")
            self.assertEqual(periods_vn[0]["start_date"], "2026-10-05")

            timezone.activate(ZoneInfo("America/New_York"))
            s_ny, e_ny, key_ny = get_time_range_bounds("7d")
            periods_ny = get_calendar_periods(self.user, "week", limit=4)
            self.assertEqual(key_ny, "7d")
            self.assertEqual(timezone.localdate(e_ny).isoformat(), "2026-10-04")
            self.assertEqual(periods_ny[0]["start_date"], "2026-09-28")

    def test_adaptive_weekly_monthly_yearly_comparison_and_zero_baseline(self):
        from datetime import datetime, timezone as dt_tz
        from analytics.services.calculations import get_weekly_comparison

        art = Artist.objects.create(spotify_id="cmp_art", name="Compare Artist")
        tr = Track.objects.create(spotify_id="cmp_tr", name="Compare Track", duration_ms=180000)
        tr.artists.add(art)

        # Chi tao lich su o ky hien tai (thang 10/2026), ky truoc (thang 09/2026) = 0 -> new_activity
        ListeningHistory.objects.create(
            user=self.user,
            track=tr,
            played_at=datetime(2026, 10, 5, 10, 0, tzinfo=dt_tz.utc),
        )
        ListeningHistory.objects.create(
            user=self.user,
            track=tr,
            played_at=datetime(2026, 10, 20, 10, 0, tzinfo=dt_tz.utc),
        )

        # Week mode
        w_res = get_weekly_comparison(
            self.user,
            datetime(2026, 10, 5, 0, 0, tzinfo=dt_tz.utc),
            datetime(2026, 10, 11, 23, 59, 59, tzinfo=dt_tz.utc),
            period_type="week",
        )
        self.assertEqual(w_res["period_type"], "week")
        self.assertEqual(w_res["granularity"], "day")
        self.assertEqual(len(w_res["series"]), 7)
        self.assertEqual(w_res["summary"]["baseline_status"], "new_activity")
        self.assertIsNone(w_res["summary"]["growth_percentage"])

        # Month mode (historical month Oct 2026 -> 5 buckets)
        m_res = get_weekly_comparison(
            self.user,
            datetime(2026, 10, 1, 0, 0, tzinfo=dt_tz.utc),
            datetime(2026, 10, 31, 23, 59, 59, tzinfo=dt_tz.utc),
            period_type="month",
        )
        self.assertEqual(m_res["period_type"], "month")
        self.assertEqual(m_res["granularity"], "week_of_month")
        self.assertEqual(len(m_res["series"]), 5)
        self.assertEqual(m_res["summary"]["total_current"], 2)
        self.assertEqual(m_res["summary"]["total_previous"], 0)
        self.assertEqual(m_res["summary"]["baseline_status"], "new_activity")
        self.assertIsNone(m_res["summary"]["growth_percentage"])

        # Add baseline in Sep 2026 -> normal growth
        ListeningHistory.objects.create(
            user=self.user,
            track=tr,
            played_at=datetime(2026, 9, 10, 10, 0, tzinfo=dt_tz.utc),
        )
        m_res_normal = get_weekly_comparison(
            self.user,
            datetime(2026, 10, 1, 0, 0, tzinfo=dt_tz.utc),
            datetime(2026, 10, 31, 23, 59, 59, tzinfo=dt_tz.utc),
            period_type="month",
        )
        self.assertEqual(m_res_normal["summary"]["baseline_status"], "normal")
        self.assertEqual(m_res_normal["summary"]["growth_percentage"], 100.0)

        # Year mode -> 12 months
        y_res = get_weekly_comparison(
            self.user,
            datetime(2026, 1, 1, 0, 0, tzinfo=dt_tz.utc),
            datetime(2026, 12, 31, 23, 59, 59, tzinfo=dt_tz.utc),
            period_type="year",
        )
        self.assertEqual(y_res["period_type"], "year")
        self.assertEqual(y_res["granularity"], "month")
        self.assertEqual(len(y_res["series"]), 12)
        self.assertEqual(y_res["summary"]["total_current"], 3)

    def test_radar_preserves_zero_values_and_reports_provenance(self):
        from datetime import timedelta
        from django.utils import timezone
        from analytics.services.calculations import get_radar_features

        tr_sp = Track.objects.create(
            spotify_id="rad_zero_tr",
            name="Zero Valence Ambient",
            duration_ms=200000,
            valence=0.0,
            energy=0.0,
            danceability=0.0,
            acousticness=1.0,
            tempo=80.0,
            features_synced=True,
            features_source="spotify",
        )
        tr_dsp = Track.objects.create(
            spotify_id="rad_dsp_tr",
            name="DSP Preview Track",
            duration_ms=200000,
            valence=0.8,
            energy=0.8,
            danceability=0.8,
            acousticness=0.2,
            tempo=120.0,
            features_synced=True,
            features_source="dsp_preview",
        )
        now = timezone.now()
        ListeningHistory.objects.create(user=self.user, track=tr_sp, played_at=now - timedelta(minutes=2))
        ListeningHistory.objects.create(user=self.user, track=tr_dsp, played_at=now - timedelta(minutes=1))

        res = get_radar_features(self.user, now - timedelta(days=7), now + timedelta(days=1))
        attrs = {item["attribute"]: item["score"] for item in res["features"]}
        self.assertEqual(attrs["valence"], 0.4)
        self.assertEqual(attrs["energy"], 0.4)
        self.assertEqual(attrs["danceability"], 0.4)
        self.assertEqual(res["provenance"]["total_plays"], 2)
        self.assertEqual(res["provenance"]["spotify"], 1)
        self.assertEqual(res["provenance"]["dsp_preview"], 1)

    def test_genre_distribution_does_not_mutate_csv_on_read(self):
        from datetime import timedelta
        from pathlib import Path
        from django.utils import timezone
        from analytics.services.calculations import get_genre_distribution

        csv_path = Path(__file__).resolve().parent / "data" / "vietnamese_artist.csv"
        before_bytes = csv_path.read_bytes()

        unknown_art = Artist.objects.create(
            spotify_id="readonly_csv_art_999",
            name="Readonly Unknown Artist XYZ 999",
            genres=[],
        )
        tr = Track.objects.create(spotify_id="readonly_csv_tr_999", name="Unknown Track", duration_ms=150000)
        tr.artists.add(unknown_art)
        now = timezone.now()
        ListeningHistory.objects.create(user=self.user, track=tr, played_at=now)

        genres = get_genre_distribution(self.user, now - timedelta(days=7), now + timedelta(days=1))
        self.assertIsInstance(genres, dict)
        after_bytes = csv_path.read_bytes()
        self.assertEqual(before_bytes, after_bytes)

    def test_invalidate_user_cache_isolates_other_users_and_namespaces(self):
        from django.core.cache import cache
        from analytics.services.caching import (
            build_analytics_cache_key,
            invalidate_user_analytics_cache,
        )

        key_u1 = build_analytics_cache_key(self.user.id, "summary", "week")
        key_u2 = build_analytics_cache_key(self.user2.id, "summary", "week")
        rag_key = "rag_query:preserved_key"

        cache.set(key_u1, {"total": 10}, 300)
        cache.set(key_u2, {"total": 20}, 300)
        cache.set(rag_key, {"answer": "still_here"}, 300)

        invalidate_user_analytics_cache(self.user.id)

        new_key_u1 = build_analytics_cache_key(self.user.id, "summary", "week")
        self.assertNotEqual(key_u1, new_key_u1)
        self.assertIsNone(cache.get(new_key_u1))
        self.assertEqual(cache.get(key_u2), {"total": 20})
        self.assertEqual(cache.get(rag_key), {"answer": "still_here"})

    def test_listening_summary_distinguishes_total_plays_from_unique_tracks(self):
        from datetime import timedelta
        from django.utils import timezone
        from analytics.services.calculations import get_listening_summary

        tr1 = Track.objects.create(spotify_id="sum_tr_1", name="Song 1", duration_ms=180000)
        tr2 = Track.objects.create(spotify_id="sum_tr_2", name="Song 2", duration_ms=240000)
        now = timezone.now()
        ListeningHistory.objects.create(user=self.user, track=tr1, played_at=now - timedelta(minutes=30))
        ListeningHistory.objects.create(user=self.user, track=tr1, played_at=now - timedelta(minutes=20))
        ListeningHistory.objects.create(user=self.user, track=tr2, played_at=now - timedelta(minutes=10))

        summary = get_listening_summary(self.user, now - timedelta(hours=1), now)
        self.assertEqual(summary["total_plays"], 3)
        self.assertEqual(summary["unique_tracks_count"], 2)

    def test_analytics_n_plus_one_query_budgets(self):
        from datetime import timedelta
        from django.utils import timezone
        from analytics.services.calculations import (
            get_genre_distribution,
            get_top_albums,
            get_top_artists,
            get_top_tracks,
        )
        from analytics.services.filters import get_calendar_periods

        now = timezone.now()
        for idx in range(8):
            art = Artist.objects.create(
                spotify_id=f"qbud_art_{idx}",
                name=f"Nghệ sĩ Việt {idx}" if idx % 2 == 0 else "Dua Lipa" if idx == 1 else f"Indie Artist {idx}",
                image_url=None if idx >= 4 else f"https://img.local/art_{idx}.jpg",
            )
            alb = Album.objects.create(
                spotify_id=f"qbud_alb_{idx}",
                name=f"Album {idx}",
                image_url=f"https://img.local/alb_{idx}.jpg",
            )
            if idx < 5:
                alb.artists.add(art)
            trk = Track.objects.create(
                spotify_id=f"qbud_trk_{idx}",
                name=f"Bài hát {idx}" if idx % 2 == 0 else f"English Song {idx}",
                duration_ms=200000,
                album=alb,
                energy=0.5,
                acousticness=0.2,
                danceability=0.5,
                tempo=115.0,
            )
            trk.artists.add(art)
            for play_idx in range(idx + 1):
                ListeningHistory.objects.create(
                    user=self.user,
                    track=trk,
                    played_at=now - timedelta(hours=play_idx + 1, days=idx),
                )

        start_dt = now - timedelta(days=30)
        end_dt = now + timedelta(days=1)

        with self.assertNumQueries(2):
            tracks = get_top_tracks(self.user, start_dt, end_dt, limit=8)
        self.assertEqual(len(tracks), 8)
        self.assertTrue(all(len(item["artists"]) == 1 for item in tracks))

        with self.assertNumQueries(3):
            artists = get_top_artists(self.user, start_dt, end_dt, limit=8)
        self.assertEqual(len(artists), 8)
        self.assertTrue(all(item["image_url"] for item in artists))

        with self.assertNumQueries(3):
            albums = get_top_albums(self.user, start_dt, end_dt, limit=8)
        self.assertEqual(len(albums), 8)
        self.assertTrue(all(len(item["artists"]) == 1 for item in albums))

        with self.assertNumQueries(3):
            genres = get_genre_distribution(self.user, start_dt, end_dt)
        self.assertEqual(genres["total_plays"], sum(range(1, 9)))

        with self.assertNumQueries(1):
            week_periods = get_calendar_periods(self.user, "week", 12)
        with self.assertNumQueries(1):
            month_periods = get_calendar_periods(self.user, "month", 12)
        with self.assertNumQueries(1):
            year_periods = get_calendar_periods(self.user, "year", 5)
        self.assertEqual(len(week_periods), 12)
        self.assertEqual(len(month_periods), 12)
        self.assertEqual(len(year_periods), 5)
        self.assertEqual(year_periods[0]["play_count"], sum(range(1, 9)))

    def test_calendar_periods_timezone_boundary_parity(self):
        from datetime import datetime, time, timedelta
        from zoneinfo import ZoneInfo
        from django.utils import timezone
        from analytics.services.filters import get_calendar_periods

        vn_tz = ZoneInfo("Asia/Ho_Chi_Minh")
        timezone.activate(vn_tz)
        try:
            today = timezone.localdate()
            monday = today - timedelta(days=today.weekday())
            trk = Track.objects.create(spotify_id="tz_trk_1", name="TZ Track", duration_ms=180000)

            in_curr_week_early = timezone.make_aware(datetime.combine(monday, time(0, 5)), vn_tz)
            prev_sunday_late = in_curr_week_early - timedelta(minutes=10)
            ListeningHistory.objects.create(user=self.user, track=trk, played_at=in_curr_week_early)
            ListeningHistory.objects.create(user=self.user, track=trk, played_at=prev_sunday_late)

            periods = get_calendar_periods(self.user, "week", 4)
            self.assertEqual(periods[0]["play_count"], 1)
            self.assertEqual(periods[1]["play_count"], 1)
        finally:
            timezone.deactivate()

    def test_artist_set_matcher_preserves_genre_accuracy(self):
        from types import SimpleNamespace
        from analytics.services.calculations import classify_artist_genres

        pop_dsp = SimpleNamespace(energy=0.68, acousticness=0.15, danceability=0.68, tempo=108.0)
        self.assertEqual(classify_artist_genres("Rosé", "APT.", track=pop_dsp), "K-Pop")
        self.assertEqual(classify_artist_genres("Vũ.", "Lạ Lùng", track=pop_dsp), "V-Pop")
        self.assertEqual(classify_artist_genres("Sơn Tùng M-TP", "Lạc Trôi", track=pop_dsp), "V-Pop")
        self.assertEqual(classify_artist_genres("Alan Walker", "Faded", track=pop_dsp), "EDM / Electronic")
        self.assertEqual(classify_artist_genres("Dua Lipa", "Levitating", track=pop_dsp), "US-UK / Pop")


