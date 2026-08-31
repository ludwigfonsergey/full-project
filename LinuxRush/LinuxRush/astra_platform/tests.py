import json

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import LessonProgress, UserActivity, UserMission, UserProfile


class RegistrationTests(TestCase):
    def test_registration_creates_profile_and_activity(self):
        response = self.client.post(reverse('register'), {
            'email': 'pilot@space.ru',
            'password1': 'secretpass123',
            'password2': 'secretpass123',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('dashboard'))
        user = User.objects.get(email='pilot@space.ru')
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        self.assertTrue(UserActivity.objects.filter(user=user, activity_type='register').exists())

    def test_duplicate_email_rejected(self):
        User.objects.create_user(username='pilot', email='pilot@space.ru', password='secretpass123')
        response = self.client.post(reverse('register'), {
            'email': 'pilot@space.ru',
            'password1': 'secretpass123',
            'password2': 'secretpass123',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(email='pilot@space.ru').count(), 1)


class DashboardTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='pilot', email='pilot@space.ru', password='secretpass123'
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)

    def test_dashboard_shows_stats_from_db(self):
        LessonProgress.objects.create(
            user=self.user, lesson_id=1,
            tasks={'task1': True, 'task2': True, 'task3': True, 'task4': False, 'task5': False},
            tasks_completed=3, completed=False,
        )
        LessonProgress.objects.create(
            user=self.user, lesson_id=2,
            tasks={'task1': True, 'task2': True, 'task3': True, 'task4': True, 'task5': True},
            tasks_completed=5, completed=True,
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        # 8 заданий * 10 + 1 пройденный урок * 50 = 130 XP, уровень = 130//100 + 1 = 2
        self.assertContains(response, 'id="stat-xp">130</h3>')
        self.assertContains(response, 'id="level-number">2</div>')


class LessonsTests(TestCase):
    def test_lessons_list_requires_login(self):
        response = self.client.get(reverse('lessons'))
        self.assertEqual(response.status_code, 302)

    def test_lessons_list_marks_completed_from_db(self):
        user = User.objects.create_user(
            username='pilot', email='pilot@space.ru', password='secretpass123'
        )
        LessonProgress.objects.create(
            user=user, lesson_id=3,
            tasks={'task1': True, 'task2': True, 'task3': True, 'task4': True, 'task5': True},
            tasks_completed=5, completed=True,
        )
        self.client.force_login(user)
        response = self.client.get(reverse('lessons'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-lesson="3">')
        self.assertNotContains(response, 'data-lesson="3" hidden')


class LessonDetailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='pilot', email='pilot@space.ru', password='secretpass123'
        )

    def test_lesson_detail_requires_login(self):
        response = self.client.get(reverse('lesson_detail', args=[1]))
        self.assertEqual(response.status_code, 302)

    def test_lesson_detail_contains_server_progress(self):
        LessonProgress.objects.create(
            user=self.user, lesson_id=1,
            tasks={'task1': True, 'task2': False, 'task3': False, 'task4': False, 'task5': False},
            tasks_completed=1, completed=False,
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse('lesson_detail', args=[1]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'server-progress-data')
        self.assertContains(response, '"task1": true')

    def test_unknown_lesson_redirects(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('lesson_detail', args=[99]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('lessons'))


class ProgressApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='pilot', email='pilot@space.ru', password='secretpass123'
        )

    def test_save_progress_requires_login(self):
        response = self.client.post(
            reverse('save_lesson_progress', args=[1]), data='{}', content_type='application/json'
        )
        self.assertEqual(response.status_code, 302)

    def test_save_progress_full_lesson(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('save_lesson_progress', args=[1]),
            data=json.dumps({'tasks': {
                'task1': True, 'task2': True, 'task3': True, 'task4': True, 'task5': True,
            }}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['tasks_completed'], 5)
        self.assertTrue(payload['completed'])
        progress = LessonProgress.objects.get(user=self.user, lesson_id=1)
        self.assertEqual(progress.tasks_completed, 5)
        self.assertTrue(progress.completed)

    def test_save_progress_partial_and_overwrite(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse('save_lesson_progress', args=[1]),
            data=json.dumps({'tasks': {'task1': True, 'task2': True, 'task3': False}}),
            content_type='application/json',
        )
        progress = LessonProgress.objects.get(user=self.user, lesson_id=1)
        self.assertEqual(progress.tasks_completed, 2)
        self.assertFalse(progress.completed)
        self.client.post(
            reverse('save_lesson_progress', args=[1]),
            data=json.dumps({'tasks': {'task1': False, 'task2': False, 'task3': False}}),
            content_type='application/json',
        )
        progress.refresh_from_db()
        self.assertEqual(progress.tasks_completed, 0)
        self.assertFalse(progress.completed)

    def test_save_progress_invalid_lesson(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('save_lesson_progress', args=[99]), data='{}', content_type='application/json'
        )
        self.assertEqual(response.status_code, 404)

    def test_save_progress_bad_json(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('save_lesson_progress', args=[1]), data='not json', content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['tasks_completed'], 0)

    def test_save_progress_non_dict_tasks_does_not_crash(self):
        self.client.force_login(self.user)
        for bad in [None, [], 'task1', 42]:
            response = self.client.post(
                reverse('save_lesson_progress', args=[1]),
                data=json.dumps({'tasks': bad}),
                content_type='application/json',
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['tasks_completed'], 0)


class LoginTests(TestCase):
    def test_login_with_different_email_case(self):
        User.objects.create_user(username='pilot', email='Pilot@Space.Ru', password='secretpass123')
        response = self.client.post(reverse('login'), {
            'email': 'pilot@space.ru',
            'password': 'secretpass123',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('dashboard'))

    def test_login_without_email_or_password(self):
        response = self.client.post(reverse('login'), {'email': '', 'password': ''})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Введите email')


class XpWidgetTests(TestCase):
    def test_lessons_page_has_server_xp(self):
        user = User.objects.create_user(
            username='pilot', email='pilot@space.ru', password='secretpass123'
        )
        LessonProgress.objects.create(
            user=user, lesson_id=1,
            tasks={'task1': True, 'task2': True, 'task3': True, 'task4': True, 'task5': True},
            tasks_completed=5, completed=True,
        )
        self.client.force_login(user)
        response = self.client.get(reverse('lessons'))
        self.assertEqual(response.status_code, 200)
        # 5 заданий * 10 + бонус 50 = 100 XP
        self.assertContains(response, 'data-server-xp="100"')

    def test_lesson_detail_has_server_xp(self):
        user = User.objects.create_user(
            username='pilot', email='pilot@space.ru', password='secretpass123'
        )
        LessonProgress.objects.create(
            user=user, lesson_id=1,
            tasks={'task1': True, 'task2': True, 'task3': True, 'task4': True, 'task5': True},
            tasks_completed=5, completed=True,
        )
        self.client.force_login(user)
        response = self.client.get(reverse('lesson_detail', args=[2]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-server-xp="100"')


class MissionTests(TestCase):
    def test_start_mission_requires_login(self):
        response = self.client.post(reverse('start_mission', args=[1]))
        self.assertEqual(response.status_code, 302)

    def test_start_mission_creates_record(self):
        user = User.objects.create_user(
            username='pilot', email='pilot@space.ru', password='secretpass123'
        )
        self.client.force_login(user)
        response = self.client.post(reverse('start_mission', args=[1]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(UserMission.objects.filter(user=user, mission_name='Запуск корабля').exists())

    def test_start_mission_unknown_id_redirects(self):
        user = User.objects.create_user(
            username='pilot', email='pilot@space.ru', password='secretpass123'
        )
        self.client.force_login(user)
        response = self.client.post(reverse('start_mission', args=[99]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('dashboard'))
