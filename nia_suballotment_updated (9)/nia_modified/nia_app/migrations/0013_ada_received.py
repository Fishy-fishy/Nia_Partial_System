from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('nia_app', '0012_alter_suballotmentadvice_total_amount'),
    ]

    operations = [
        migrations.CreateModel(
            name='AdaReceived',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ada_no', models.CharField(max_length=100, verbose_name='ADA No.')),
                ('lk', models.CharField(blank=True, max_length=100, verbose_name='LK')),
                ('ada_number', models.CharField(blank=True, max_length=100, verbose_name='ADA Number')),
                ('ada_date', models.DateField(blank=True, null=True, verbose_name='ADA Date')),
                ('ada_amount', models.DecimalField(decimal_places=2, default=0, max_digits=15, verbose_name='ADA Amount')),
                ('account_number', models.CharField(blank=True, max_length=100, verbose_name='Account Number')),
                ('hca_brab', models.CharField(blank=True, max_length=200, verbose_name='HCA/BRAB')),
                ('delete_demand', models.CharField(blank=True, max_length=200, verbose_name='Delete / Demand No.')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'ADA Received',
                'verbose_name_plural': 'ADA Received',
                'ordering': ['-created_at'],
            },
        ),
    ]