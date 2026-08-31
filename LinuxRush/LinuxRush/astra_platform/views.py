import json

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from .models import LessonProgress, UserActivity, UserMission, UserProfile

TOTAL_LESSONS = 9
TASKS_PER_LESSON = 5
XP_PER_TASK = 10
XP_PER_LESSON = 50
XP_PER_LEVEL = 100

MISSIONS = {
    1: {
        'title': 'Запуск корабля',
        'description': 'Основы установки Astra Linux',
        'lessons': (1, 3),
    },
    2: {
        'title': 'Защита галактики',
        'description': 'Системы безопасности',
        'lessons': (4, 6),
    },
    3: {
        'title': 'Межзвёздные сети',
        'description': 'Сетевые технологии',
        'lessons': (7, 9),
    },
}


def compute_stats(user):
    """Считает статистику так же, как static/js/xp.js на клиенте."""
    agg = LessonProgress.objects.filter(user=user).aggregate(
        tasks=Sum('tasks_completed'),
        lessons=Count('id', filter=Q(completed=True)),
    )
    tasks_completed = agg['tasks'] or 0
    lessons_completed = agg['lessons'] or 0
    total_xp = tasks_completed * XP_PER_TASK + lessons_completed * XP_PER_LESSON
    level = total_xp // XP_PER_LEVEL + 1
    return {
        'tasks_completed': tasks_completed,
        'lessons_completed': lessons_completed,
        'total_xp': total_xp,
        'level': level,
    }


def home(request):
    return render(request, 'home.html')


def demo(request):
    """Интерактивная демонстрация платформы без регистрации."""
    return render(request, 'demo.html')


def login_view(request):
    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip().lower()
        password = request.POST.get('password')

        if not email:
            messages.error(request, 'Введите email')
        elif not password:
            messages.error(request, 'Введите пароль')
        elif User.objects.filter(email__iexact=email).exists():
            user = User.objects.get(email__iexact=email)
            user = authenticate(request, username=user.username, password=password)

            if user is not None:
                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                messages.success(request, f'Добро пожаловать, {user.username}!')
                next_url = request.POST.get('next') or request.GET.get('next')
                if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                    return redirect(next_url)
                return redirect('dashboard')
            else:
                messages.error(request, 'Неправильный пароль')
        else:
            messages.error(request, 'Пользователь с таким email не найден')

    return render(request, 'login.html')


def logout_view(request):
    logout(request)
    messages.success(request, 'Вы успешно вышли из системы')
    return redirect('home')


def register_view(request):
    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip().lower()
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        
        if not email or '@' not in email or not email.split('@')[0]:
            messages.error(request, 'Введите корректный email')
        elif password1 != password2:
            messages.error(request, 'Пароли не совпадают')
        elif User.objects.filter(email__iexact=email).exists():
            messages.error(request, 'Email уже используется')
        elif len(password1 or '') < 8:
            messages.error(request, 'Пароль должен быть минимум 8 символов')
        else:
            username = email.split('@')[0]
            base_username = username
            counter = 1
            while User.objects.filter(username=username).exists():
                username = f"{base_username}_{counter}"
                counter += 1
            
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password1
            )
            
            UserActivity.objects.create(
                user=user,
                activity_type='register',
                activity_description='Регистрация на платформе'
            )
            
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            messages.success(request, f'Регистрация успешна! Добро пожаловать, {username}!')
            return redirect('dashboard')
    
    return render(request, 'register.html')


@login_required
def dashboard(request):
    user = request.user
    profile, _ = UserProfile.objects.get_or_create(user=user)

    stats = compute_stats(user)
    total_xp = stats['total_xp']
    level = stats['level']

    user_missions = []
    for mission_id, mission in MISSIONS.items():
        lessons_range = mission['lessons']
        completed_in_mission = LessonProgress.objects.filter(
            user=user,
            lesson_id__gte=lessons_range[0],
            lesson_id__lte=lessons_range[1],
            completed=True,
        ).count()
        total = lessons_range[1] - lessons_range[0] + 1
        progress = round(completed_in_mission / total * 100) if total else 0

        if progress == 0:
            status = 'Не начата'
        elif progress == 100:
            status = 'Завершена'
        else:
            status = 'В процессе'

        user_missions.append({
            'id': mission_id,
            'title': mission['title'],
            'description': mission['description'],
            'progress': progress,
            'lessons_completed': completed_in_mission,
            'total_lessons': total,
            'completed': progress == 100,
            'status': status,
        })

    completed_missions = sum(1 for m in user_missions if m['completed'])

    profile.total_xp = total_xp
    profile.level = level
    profile.completed_missions = completed_missions
    profile.experience = total_xp
    profile.save()

    user_stats = {
        'completed_missions': completed_missions,
        'total_missions': len(MISSIONS),
        'total_xp': total_xp,
        'achievements': stats['tasks_completed'],
        'streak_days': profile.streak_days,
        'level': level,
        'registration_date': user.date_joined.strftime("%d.%m.%Y"),
        'days_since_registration': (timezone.localdate() - user.date_joined.date()).days,
    }

    activities = UserActivity.objects.filter(user=user)[:5]
    recent_activities = []
    for activity in activities:
        icon_map = {
            'register': 'user-plus',
            'login': 'sign-in-alt',
            'mission': 'rocket',
            'lesson': 'graduation-cap',
        }
        recent_activities.append({
            'icon': icon_map.get(activity.activity_type, 'star'),
            'title': activity.activity_type,
            'description': activity.activity_description,
            'time': activity.timestamp.strftime("%d.%m.%Y %H:%M"),
        })

    if not recent_activities:
        recent_activities = [
            {
                'icon': 'user-plus',
                'title': 'Регистрация',
                'description': f'Вы присоединились к космической эскадре {user.date_joined.strftime("%d.%m.%Y")}',
                'time': 'Только что'
            },
            {
                'icon': 'rocket',
                'title': 'Начало пути',
                'description': 'Ваше космическое путешествие началось!',
                'time': 'Сегодня'
            }
        ]

    if user.last_login and timezone.localdate(user.last_login) == timezone.localdate():
        recent_activities.insert(0, {
            'icon': 'sign-in-alt',
            'title': 'Вход в систему',
            'description': 'Вы вошли в космический кабинет',
            'time': 'Сегодня'
        })

    context = {
        'user': user,
        'user_stats': user_stats,
        'user_missions': user_missions,
        'recent_activities': recent_activities,
    }
    
    return render(request, 'dashboard.html', context)


@login_required
def lessons(request):
    """Страница со списком всех уроков"""
    lessons_meta = {
        1: ('Урок 1: Знакомство с Astra Linux', 'Введение в операционную систему Astra Linux. Основные особенности и возможности.'),
        2: ('Урок 2: Терминал и команды', 'Основные команды терминала Linux. Навигация по файловой системе.'),
        3: ('Урок 3: Файловая система', 'Структура файловой системы Linux. Организация космического корабля.'),
        4: ('Урок 4: Управление пакетами', 'Работа с менеджерами пакетов. Установка и обновление программ.'),
        5: ('Урок 5: Пользователи и группы', 'Управление пользователями, группами и правами доступа.'),
        6: ('Урок 6: Сеть и безопасность', 'Настройка сети и основы безопасности в Linux.'),
        7: ('Урок 7: Графические оболочки', 'Обзор графических интерфейсов в Linux.'),
        8: ('Урок 8: Bash-скриптинг', 'Создание космических скриптов для автоматизации задач.'),
        9: ('Урок 9: SQLite — Космическая база данных', 'Основы работы с базами данных на примере SQLite.'),
    }

    completed_lessons = set(
        LessonProgress.objects.filter(user=request.user, completed=True)
        .values_list('lesson_id', flat=True)
    )

    context = {
        'available_lessons': [
            {
                'id': lesson_id,
                'title': meta[0],
                'description': meta[1],
                'completed': lesson_id in completed_lessons,
            }
            for lesson_id, meta in lessons_meta.items()
        ],
        'xp_total': compute_stats(request.user)['total_xp'],
    }
    return render(request, 'lessons_list.html', context)


@login_required
@ensure_csrf_cookie
def lesson_detail(request, lesson_id):
    """Страница одного конкретного урока"""

    # Метаданные уроков (содержимое уроков — в файлах templates/lessons/lesson<N>.html)
    lessons_meta = {
        1: {
            'title': 'Урок 1: Знакомство с Astra Linux',
            'description': 'Введение в российскую операционную систему',
            'next_lesson': 2,
            'prev_lesson': None
        },
        2: {
            'title': 'Урок 2: Терминал и команды',
            'description': 'Основные команды и работа с терминалом',
            'next_lesson': 3,
            'prev_lesson': 1
        },
        3: {
            'title': 'Урок 3: Файловая система',
            'description': 'Структура космического корабля',
            'next_lesson': 4,
            'prev_lesson': 2
        },
        4: {
            'title': 'Урок 4: Управление пакетами',
            'description': 'Менеджеры пакетов и установка программ',
            'next_lesson': 5,
            'prev_lesson': 3
        },
        5: {
            'title': 'Урок 5: Пользователи и группы',
            'description': 'Экипаж космического корабля',
            'next_lesson': 6,
            'prev_lesson': 4
        },
        6: {
            'title': 'Урок 6: Сеть и безопасность',
            'description': 'Защита космического корабля',
            'next_lesson': 7,
            'prev_lesson': 5
        },
        7: {
            'title': 'Урок 7: Графические оболочки',
            'description': 'Командный мостик космического корабля',
            'next_lesson': 8,
            'prev_lesson': 6
        },
        8: {
            'title': 'Урок 8: Bash-скриптинг',
            'description': 'Создание космических скриптов для автоматизации',
            'next_lesson': 9,
            'prev_lesson': 7
        },
        9: {
            'title': 'Урок 9: SQLite — Космическая база данных',
            'description': 'Основы работы с базами данных на примере SQLite',
            'next_lesson': None,
            'prev_lesson': 8
        },
    }

    # Проверяем, существует ли урок
    if lesson_id not in lessons_meta:
        return redirect('lessons')

    lesson = dict(lessons_meta[lesson_id])
    lesson['content'] = render_to_string(f'lessons/lesson{lesson_id}.html')

    progress = LessonProgress.objects.filter(user=request.user, lesson_id=lesson_id).first()

    context = {
        'lesson': lesson,
        'lesson_id': lesson_id,
        'next_lesson': lesson['next_lesson'],
        'prev_lesson': lesson['prev_lesson'],
        'lesson_progress': progress.tasks if progress else None,
        'xp_total': compute_stats(request.user)['total_xp'],
    }

    return render(request, 'lesson_detail.html', context)


@login_required
@require_POST
def save_lesson_progress(request, lesson_id):
    """Сохранение прогресса урока с клиента (дублирует localStorage на сервере)."""
    if lesson_id < 1 or lesson_id > TOTAL_LESSONS:
        return JsonResponse({'error': 'Урок не найден'}, status=404)

    try:
        data = json.loads(request.body or b'{}')
    except ValueError:
        data = {}

    tasks = data.get('tasks')
    if not isinstance(tasks, dict):
        tasks = {}
    done = min(sum(1 for v in tasks.values() if v), TASKS_PER_LESSON)
    completed = done >= TASKS_PER_LESSON

    progress, _ = LessonProgress.objects.update_or_create(
        user=request.user,
        lesson_id=lesson_id,
        defaults={
            'tasks': tasks,
            'tasks_completed': done,
            'completed': completed,
        },
    )

    return JsonResponse({
        'ok': True,
        'lesson_id': lesson_id,
        'tasks_completed': progress.tasks_completed,
        'completed': progress.completed,
    })


def about(request):
    context = {
        'ducks': [
            {
                'name': 'Кряк',
                'role': 'Молодой космонавт',
                'description': 'Только начинает свой путь в изучении Astra Linux. Энтузиаст с большими амбициями.',
                'fun_fact': 'Обожает космические печенья',
                'icon': 'user-astronaut'
            },
            {
                'name': 'Др. Крядберг',
                'role': 'Опытный учёный',
                'description': 'Глубоко изучил Astra Linux и готов делиться знаниями с новичками.',
                'fun_fact': 'Коллекционирует редкие команды Linux',
                'icon': 'user-graduate'
            },
            {
                'name': 'Крякель',
                'role': 'Гениальный инженер',
                'description': 'Создал космический корабль для путешествий по миру Linux.',
                'fun_fact': 'Может починить любой сервер голыми руками',
                'icon': 'cogs'
            },
        ],
        'program_lessons': [
            {
                'id': 1,
                'title': 'Знакомство с Astra Linux',
                'short': 'Что такое операционная система, редакции и особенности Astra Linux',
                'icon': 'rocket'
            },
            {
                'id': 2,
                'title': 'Терминал и команды',
                'short': 'Навигация по файловой системе, основные команды',
                'icon': 'terminal'
            },
            {
                'id': 3,
                'title': 'Файловая система',
                'short': 'Структура каталогов, создание и копирование файлов',
                'icon': 'folder-open'
            },
            {
                'id': 4,
                'title': 'Управление пакетами',
                'short': 'Установка и обновление программ через apt',
                'icon': 'boxes-stacked'
            },
            {
                'id': 5,
                'title': 'Пользователи и группы',
                'short': 'Права доступа, создание пользователей и групп',
                'icon': 'users'
            },
            {
                'id': 6,
                'title': 'Сеть и безопасность',
                'short': 'Настройка сети, ping, ssh и файрвол',
                'icon': 'shield-halved'
            },
            {
                'id': 7,
                'title': 'Графические оболочки',
                'short': 'Окружение рабочего стола и приложения',
                'icon': 'display'
            },
            {
                'id': 8,
                'title': 'Bash-скриптинг',
                'short': 'Автоматизация задач с помощью скриптов',
                'icon': 'code'
            },
            {
                'id': 9,
                'title': 'SQLite — база данных',
                'short': 'Основы SQL на примере космической базы данных',
                'icon': 'database'
            },
        ],
        'how_it_works': [
            {
                'icon': 'fa-terminal',
                'title': '1. Читай историю',
                'description': 'Каждый урок — космическая история о жизни экипажа корабля, где разбираются реальные задачи Astra Linux.'
            },
            {
                'icon': 'fa-keyboard',
                'title': '2. Выполняй задания в терминале',
                'description': 'Прямо в браузере вводи команды в учебный терминал. Система проверяет их и подсказывает, если что-то не так.'
            },
            {
                'icon': 'fa-star',
                'title': '3. Получай XP и уровни',
                'description': 'За каждое задание начисляются очки опыта. Пройди все задания урока — и получишь бонусные XP и достижения.'
            },
        ],
        'faq': [
            {
                'q': 'Нужно ли устанавливать Linux, чтобы учиться?',
                'a': 'Нет. Все задания выполняются в учебном терминале прямо в браузере — ничего устанавливать не нужно.'
            },
            {
                'q': 'Как сохраняется мой прогресс?',
                'a': 'Прогресс по каждому уроку сохраняется автоматически в вашем браузере, поэтому можно возвращаться к урокам в любое время.'
            },
            {
                'q': 'Подойдёт ли курс новичку?',
                'a': 'Да! Курс начинается с самых основ и рассчитан на людей без опыта работы с Linux. Утки-космонавты всё объяснят.'
            },
            {
                'q': 'Это бесплатно?',
                'a': 'Да, LinuxRush полностью бесплатен. Достаточно зарегистрироваться и начать путешествие.'
            },
        ],
    }
    return render(request, 'about.html', context)


@login_required
def start_mission(request, mission_id):
    mission = MISSIONS.get(mission_id)
    if mission is None:
        return redirect('dashboard')

    UserMission.objects.get_or_create(
        user=request.user,
        mission_name=mission['title'],
        defaults={'mission_description': mission['description']},
    )

    UserActivity.objects.create(
        user=request.user,
        activity_type='mission',
        activity_description=f'Начата миссия «{mission["title"]}»'
    )

    messages.info(request, f'Миссия «{mission["title"]}» начата! Удачи в изучении!')
    return redirect('lessons')
