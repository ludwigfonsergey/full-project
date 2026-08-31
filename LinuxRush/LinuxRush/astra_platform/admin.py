from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import UserProfile, UserMission, UserActivity, LessonProgress


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'level', 'experience', 'total_xp',
                    'completed_missions', 'achievements', 'streak_days',
                    'registration_date', 'last_active')
    list_filter = ('level', 'streak_days')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('registration_date', 'last_active')


@admin.register(UserMission)
class UserMissionAdmin(admin.ModelAdmin):
    list_display = ('user', 'mission_name', 'progress', 'lessons_completed',
                    'total_lessons', 'completed', 'started_at', 'completed_at')
    list_filter = ('completed',)
    search_fields = ('user__username', 'mission_name')


@admin.register(UserActivity)
class UserActivityAdmin(admin.ModelAdmin):
    list_display = ('user', 'activity_type', 'activity_description', 'timestamp')
    list_filter = ('activity_type',)
    search_fields = ('user__username', 'activity_description')


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ('user', 'lesson_id', 'tasks_completed', 'completed', 'updated_at')
    list_filter = ('completed', 'lesson_id')
    search_fields = ('user__username',)


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Профиль'


admin.site.unregister(User)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    inlines = [UserProfileInline]
