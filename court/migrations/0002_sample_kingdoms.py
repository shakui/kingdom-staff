from django.db import migrations


def seed(apps, schema_editor):
    kingdom = apps.get_model("court", "Kingdom")
    trial = apps.get_model("court", "Trial")
    question = apps.get_model("court", "Question")
    for name, code, last in [
        ("Альден", "ALD", "Готовы ли вы нести дозор у северных ворот?"),
        ("Вестмар", "WES", "Умеете ли вы читать морские карты?"),
        ("Ривендор", "RIV", "Сможете ли вы провести караван через горный перевал?"),
    ]:
        test = trial.objects.create(kingdom=kingdom.objects.create(name=name), code=code)
        for text in [
            "Готовы ли вы соблюдать законы королевства?",
            "Можно ли передавать королевскую печать посторонним?",
            last,
        ]:
            question.objects.create(trial=test, text=text)


class Migration(migrations.Migration):
    dependencies = [("court", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
