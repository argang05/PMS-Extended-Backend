from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ("scoring", "0011_employeepotentialassessment_customization_draft"),
    ]

    operations = [
        migrations.AddField(
            model_name="employeepotentialassessment",
            name="rm_swot",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="employeepotentialassessment",
            name="skip_swot",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="employeeanalyticsrelease",
            name="show_rm_swot",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="employeeanalyticsrelease",
            name="show_skip_swot",
            field=models.BooleanField(default=False),
        ),
    ]