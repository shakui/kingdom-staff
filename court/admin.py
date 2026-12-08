from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from .models import Event, Kingdom, Question, Trial, User

admin.site.site_header = "Кадровая служба королевства"
admin.site.register(Kingdom)


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1
    min_num = 1
    validate_min = True


@admin.register(Trial)
class TrialAdmin(admin.ModelAdmin):
    list_display = ("kingdom", "code")
    inlines = [QuestionInline]


@admin.register(User)
class CourtUserAdmin(UserAdmin):
    list_display = ("username", "first_name", "role", "kingdom", "king", "is_staff")
    fieldsets = UserAdmin.fieldsets + (("Служба", {"fields": ("role", "kingdom", "age", "king")}),)
    readonly_fields = ("role", "kingdom", "king")


@admin.action(description="Экспортировать выбранные события в Excel", permissions=["view"])
def export_excel(modeladmin, request, queryset):
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Журнал")
    sheet.freeze_panes = "A2"
    for column, width in zip("ABCD", (24, 28, 32, 48)):
        sheet.column_dimensions[column].width = width
    sheet.append(["Дата и время (МСК)", "Логин", "Действие", "Подробности"])
    for event in queryset.iterator():
        row = [timezone.localtime(event.created_at).replace(tzinfo=None)]
        for value in (event.actor, event.get_action_display(), event.detail):
            cell = WriteOnlyCell(sheet, value=value)
            cell.data_type = "s"
            row.append(cell)
        sheet.append(row)
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="court-events.xlsx"'
    book.save(response)
    return response


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "detail")
    list_filter = ("action", "created_at")
    search_fields = ("actor", "detail")
    actions = [export_excel]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
