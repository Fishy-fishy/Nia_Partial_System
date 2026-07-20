from django import forms
from .models import SubAllotmentAdvice, AllotmentStatement, AdaReceived


class SubAllotmentAdviceForm(forms.ModelForm):
    class Meta:
        model = SubAllotmentAdvice
        exclude = ['created_at', 'updated_at']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if field_name != 'advice_number':
                field.required = False
        if not self.instance.pk:
            self.fields['calendar_year'].initial = 2025
            self.fields['region'].initial = '13'
            self.fields['fund_code'].initial = '501'
            self.fields['to_office'].initial = 'REGIONAL IRRIGATION MANAGER'
            self.fields['total_amount'].initial = 0

    def clean_advice_number(self):          # ← moved INSIDE the class (4-space indent)
        value = self.cleaned_data.get('advice_number')
        qs = SubAllotmentAdvice.objects.filter(advice_number=value)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            count = 2
            new_value = f"{value} ({count})"
            while SubAllotmentAdvice.objects.filter(advice_number=new_value).exists():
                count += 1
                new_value = f"{value} ({count})"
            return new_value
        return value


class AllotmentStatementForm(forms.ModelForm):
    class Meta:
        model = AllotmentStatement
        fields = ['project_name', 'ada_number',
                  'allotment_received', 'ada_received', 'object_code', 'date', 'remarks']
        widgets = {
            'sub_allotment_record': forms.Select(attrs={'class': 'af-input', 'id': 'id_sub_allotment_record'}),
            'project_name':         forms.HiddenInput(attrs={'id': 'id_project_name'}),
            'ada_number':           forms.HiddenInput(attrs={'id': 'id_ada_number'}),
            'allotment_received':   forms.HiddenInput(attrs={'id': 'id_allotment_received'}),
            'ada_received':         forms.HiddenInput(attrs={'id': 'id_ada_received'}),
            'object_code':          forms.HiddenInput(attrs={'id': 'id_object_code'}),
            'date':                 forms.DateInput(attrs={'type': 'date', 'class': 'af-input'}),
            'remarks':              forms.Textarea(attrs={'class': 'af-input', 'rows': 3, 'placeholder': 'Optional remarks...'}),
        }


class AdaReceivedForm(forms.ModelForm):
    class Meta:
        model = AdaReceived
        fields = ['advice', 'fund', 'ada_no', 'lk', 'ada_number', 'ada_date', 'ada_amount', 'account_number', 'hca_brab', 'delete_demand']
        widgets = {
            'advice':         forms.Select(attrs={'class': 'form-input'}),
            'fund':           forms.Select(attrs={'class': 'form-input'}),
            'ada_no':         forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. 2025-10-001'}),
            'lk':             forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'LK reference'}),
            'ada_number':     forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'ADA Number'}),
            'ada_date':       forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'ada_amount':     forms.NumberInput(attrs={'class': 'form-input', 'placeholder': '0.00', 'step': '0.01'}),
            'account_number': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Account Number'}),
            'hca_brab':       forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g.NCA-BMB-C-25-0000849'}),
            'delete_demand':  forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Delete / Demand No.'}),
        }
        labels = {
            'advice': 'ASA Advice (which allotment this ADA pays out)',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Show a friendlier label than the default __str__ in the dropdown,
        # and order by most recent so new ASAs are easy to find.
        self.fields['advice'].queryset = SubAllotmentAdvice.objects.order_by('-date', '-created_at')
        self.fields['advice'].required = False
        self.fields['advice'].empty_label = '— Not linked to an ASA yet —'
        self.fields['advice'].label_from_instance = lambda obj: (
            f"{obj.advice_number} — {obj.description}" if obj.description else obj.advice_number
        )