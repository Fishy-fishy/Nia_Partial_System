import json
import re
from urllib.parse import urlencode
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import SubAllotmentAdvice, ProvinceAllotment, CISAllotment, ProgramOfWork, ProgramOfWorkItem
from .forms import SubAllotmentAdviceForm
from .models import AllotmentStatement
from django.db.models.functions import ExtractYear
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import calendar
from decimal import Decimal
from datetime import date as date_cls
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.contrib.auth.decorators import login_required

from django.contrib.auth.hashers import make_password
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.contrib.auth import update_session_auth_hash




def asa_short(value):
    """Turns '501-2025-024LFPs' into '2025-024'."""
    if not value:
        return value
    match = re.search(r'(\d{4}-\d+)', value)
    return match.group(1) if match else value


def extract_years(fund_code):
    nums = SubAllotmentAdvice.objects.filter(
        advice_number__icontains=fund_code
    ).values_list('advice_number', flat=True)
    years = set()
    for num in nums:
        parts = num.split('-')
        for part in parts:
            if part.isdigit() and len(part) == 4:
                years.add(int(part))
    return sorted(years)


def extract_gaa_years(fund_code):
    nums = SubAllotmentAdvice.objects.filter(
        advice_number__icontains=fund_code
    ).values_list('gaa_saro_number', flat=True)
    years = set()
    pattern = re.compile(r'(\d{4})\s*GAA|GAA\s*(\d{4})', re.IGNORECASE)
    for val in nums:
        if not val:
            continue
        match = pattern.search(val)
        if match:
            year_str = match.group(1) or match.group(2)
            years.add(int(year_str))
    return sorted(years)


def extract_gaa_year_single(value):
    """
    Parses a single GAA year out of a gaa_saro_number string, e.g.
    'NBC No. 592, RA No. 11975 / FY GAA 2024' -> 2024.
    Returns None if no GAA year is found.
    """
    if not value:
        return None
    match = re.search(r'(\d{4})\s*GAA|GAA\s*(\d{4})', value, re.IGNORECASE)
    if match:
        year_str = match.group(1) or match.group(2)
        return int(year_str)
    return None


def extract_ada_years(fund_code):
    from .models import AdaReceived
    years = (
        AdaReceived.objects.filter(fund=fund_code, ada_date__isnull=False)
        .annotate(yr=ExtractYear('ada_date'))
        .values_list('yr', flat=True)
        .distinct()
    )
    return sorted(set(years))


STOPWORDS = {'of', 'and', 'the', 'for', 'to', 'in', 'a', 'an', 'various', 'project', 'projects'}


def shorten_project_name(name):
    if not name:
        return ''
    paren_match = re.search(r'\(([A-Z]{2,})\)', name)
    if paren_match:
        return paren_match.group(1)
    words = re.findall(r"[A-Za-z']+", name)
    significant = [w for w in words if w.lower() not in STOPWORDS]
    if not significant:
        significant = words
    acronym = ''.join(w[0].upper() for w in significant[:6] if w)
    if len(acronym) >= 2:
        return acronym
    return (name[:18] + '…') if len(name) > 18 else name


def search_suggestions(request):
    term = request.GET.get('term', '')
    suggestions = []
    if term:
        records = SubAllotmentAdvice.objects.filter(
            Q(advice_number__icontains=term) |
            Q(description__icontains=term) |
            Q(region__icontains=term) |
            Q(to_location__icontains=term)
        )[:10]
        for record in records:
            suggestions.append({
                'id': record.id,
                'advice_number': record.advice_number,
                'description': record.description,
            })
    return JsonResponse(suggestions, safe=False)


def index(request):
    q = request.GET.get('q', '')
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        results = SubAllotmentAdvice.objects.filter(
            Q(advice_number__icontains=q)
        ).prefetch_related('province_allotments__cis_allotments')
        return JsonResponse({
            'results': [
                {
                    'pk': r.pk,
                    'advice_number': r.advice_number,
                    'description': r.description or '',
                    'total_amount': str(r.total_amount),
                    'cis_list': [
                        cis.cis_name
                        for prov in r.province_allotments.all()
                        for cis in prov.cis_allotments.all()
                    ],
                }
                for r in results
            ]
        })

    fund = request.GET.get('fund', '')
    year = request.GET.get('year', '')
    gaa_year = request.GET.get('gaa_year', '')
    month = request.GET.get('month', '')
    search_query = request.GET.get('search_query', '')

    advices = SubAllotmentAdvice.objects.prefetch_related(
        'province_allotments__cis_allotments'
    ).all()

    if fund:
        advices = advices.filter(advice_number__icontains=fund)
    if year:
        advices = advices.filter(advice_number__icontains=year)
    if gaa_year:
        advices = advices.filter(gaa_saro_number__icontains=f'GAA {gaa_year}')
    if month:
        advices = advices.filter(date__month=int(month))
    if search_query:
        advices = advices.filter(
            Q(advice_number__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(region__icontains=search_query) |
            Q(to_location__icontains=search_query)
        )

    return render(request, 'nia_app/index.html', {
        'advices': advices,
        'active_fund': fund,
        'active_year': year,
        'active_gaa_year': gaa_year,
        'active_month': month,
        'search_query': search_query,
        'cob_years': extract_years('COB'),
        'lfps_years': extract_years('LFPs'),
        'carp_years': extract_years('CARP'),
        'cob_gaa_years': extract_gaa_years('COB'),
        'lfps_gaa_years': extract_gaa_years('LFPs'),
        'carp_gaa_years': extract_gaa_years('CARP'),
        'sof_source': 'sub',
    })


def asa_search(request):
    q = request.GET.get('q', '')
    results = SubAllotmentAdvice.objects.filter(
        Q(advice_number__icontains=q)
    ).prefetch_related('province_allotments__cis_allotments')[:10]
    return JsonResponse({
        'results': [
            {
                'pk': r.pk,
                'advice_number': r.advice_number,
                'description': r.description or '',
                'total_amount': str(r.total_amount),
                'cis_list': [
                    cis.cis_name
                    for prov in r.province_allotments.all()
                    for cis in prov.cis_allotments.all()
                ],
            }
            for r in results
        ]
    })


def cis_by_advice(request):
    advice_id = request.GET.get('advice_id')
    ada_id = request.GET.get('ada_id')
    results = []
    if advice_id:
        cis_qs = CISAllotment.objects.filter(
            province_allotment__sub_allotment_id=advice_id
        ).select_related('province_allotment').order_by(
            'province_allotment__order', 'order'
        )
        # Pre-fill amounts if editing an existing ADA record
        applied_by_cis = {}
        if ada_id:
            from .models import AdaReceivedCIS
            applied_by_cis = {
                a.cis_allotment_id: str(a.amount)
                for a in AdaReceivedCIS.objects.filter(ada_id=ada_id)
            }
        for c in cis_qs:
            results.append({
                'id': c.id,
                'cis_number': c.cis_name,
                'description': c.province_allotment.province_name,
                'amount': str(c.amount),
                'applied': applied_by_cis.get(c.id, ''),
            })
    return JsonResponse({'results': results})


def create_advice(request):
    if request.method == 'POST':
        post_data = request.POST.copy()
        total_str = post_data.get('total_amount', '0').replace(',', '')
        post_data['total_amount'] = total_str if total_str else '0'
        form = SubAllotmentAdviceForm(post_data)
        try:
            provinces_data = json.loads(request.POST.get('provinces_data', '[]'))
        except json.JSONDecodeError:
            provinces_data = []
        if form.is_valid():
            advice = form.save(commit=False)
            advice.asa_received_date = request.POST.get('asa_received_date') or None
            advice.amount_in_words = request.POST.get('amount_in_words', '')
            advice.save()
            for p_idx, prov in enumerate(provinces_data):
                prov_obj = ProvinceAllotment.objects.create(
                    sub_allotment=advice,
                    province_name=prov.get('name', ''),
                    province_total=prov.get('total', 0) or 0,
                    order=p_idx,
                )
                for c_idx, cis in enumerate(prov.get('cis_list', [])):
                    CISAllotment.objects.create(
                        province_allotment=prov_obj,
                        cis_name=cis.get('name', ''),
                        amount=cis.get('amount', 0) or 0,
                        order=c_idx,
                    )
            messages.success(request, f'Record "{advice.advice_number}" saved successfully!')
            return redirect('detail_advice', pk=advice.pk)
        else:
            messages.error(request, 'Please fix the errors below.')
            fund = request.GET.get('fund', '')
            return render(request, 'nia_app/form.html', {
                'form': form,
                'title': 'New Sub-Allotment Advice',
                'action': 'Create',
                'existing_provinces': request.POST.get('provinces_data', '[]'),
                'submitted': request.POST,
                'fund': fund,
            })
    else:
        form = SubAllotmentAdviceForm()
    fund = request.GET.get('fund', '')
    return render(request, 'nia_app/form.html', {
        'form': form, 'title': 'New Sub-Allotment Advice', 'action': 'Create',
        'fund': fund,
    })


def detail_advice(request, pk):
    advice = get_object_or_404(
        SubAllotmentAdvice.objects.prefetch_related('province_allotments__cis_allotments'), pk=pk)
    fund = request.GET.get('fund', '')
    year = request.GET.get('year', '')
    month = request.GET.get('month', '')
    if not fund:
        num = advice.advice_number.upper()
        if 'COB' in num: fund = 'COB'
        elif 'CARP' in num: fund = 'CARP'
        elif 'LFP' in num: fund = 'LFPs'
        else: fund = ''
    back_params = {}
    if fund: back_params['fund'] = fund
    if year: back_params['year'] = year
    if month: back_params['month'] = month
    back_qs = urlencode(back_params)
    return render(request, 'nia_app/detail.html', {
        'advice': advice,
        'fund': fund,
        'year': year,
        'month': month,
        'back_qs': back_qs,
    })


def edit_advice(request, pk):
    advice = get_object_or_404(SubAllotmentAdvice, pk=pk)
    fund = request.GET.get('fund', '')
    year = request.GET.get('year', '')
    month = request.GET.get('month', '')
    if request.method == 'POST':
        post_data = request.POST.copy()
        total_str = post_data.get('total_amount', '0').replace(',', '')
        post_data['total_amount'] = total_str if total_str else '0'
        form = SubAllotmentAdviceForm(post_data, instance=advice)
        try:
            provinces_data = json.loads(request.POST.get('provinces_data', '[]'))
        except json.JSONDecodeError:
            provinces_data = []
        if form.is_valid():
            advice = form.save(commit=False)
            advice.asa_received_date = request.POST.get('asa_received_date') or None
            advice.amount_in_words = request.POST.get('amount_in_words', '')
            advice.save()
            advice.province_allotments.all().delete()
            for p_idx, prov in enumerate(provinces_data):
                prov_obj = ProvinceAllotment.objects.create(
                    sub_allotment=advice,
                    province_name=prov.get('name', ''),
                    province_total=prov.get('total', 0) or 0,
                    order=p_idx,
                )
                for c_idx, cis in enumerate(prov.get('cis_list', [])):
                    CISAllotment.objects.create(
                        province_allotment=prov_obj,
                        cis_name=cis.get('name', ''),
                        amount=cis.get('amount', 0) or 0,
                        order=c_idx,
                    )
            messages.success(request, 'Record updated successfully!')
            redirect_params = {}
            if fund: redirect_params['fund'] = fund
            if year: redirect_params['year'] = year
            if month: redirect_params['month'] = month
            redirect_qs = urlencode(redirect_params)
            redirect_url = reverse('detail_advice', kwargs={'pk': advice.pk})
            if redirect_qs:
                redirect_url += '?' + redirect_qs
            return redirect(redirect_url)
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        form = SubAllotmentAdviceForm(instance=advice)
    existing_provinces = [
        {
            'name': p.province_name,
            'total': float(p.province_total),
            'cis_list': [{'name': c.cis_name, 'amount': float(c.amount)} for c in p.cis_allotments.all()]
        }
        for p in advice.province_allotments.all()
    ]
    if not fund:
        num = advice.advice_number.upper()
        if 'COB' in num: fund = 'COB'
        elif 'CARP' in num: fund = 'CARP'
        elif 'LFP' in num: fund = 'LFPs'
        else: fund = ''
    back_params = {}
    if fund: back_params['fund'] = fund
    if year: back_params['year'] = year
    if month: back_params['month'] = month
    back_qs = urlencode(back_params)
    return render(request, 'nia_app/form.html', {
        'form': form,
        'title': f'Edit — {advice.advice_number}',
        'action': 'Update',
        'existing_provinces': json.dumps(existing_provinces),
        'advice': advice,
        'fund': fund,
        'year': year,
        'month': month,
        'back_qs': back_qs,
    })


def delete_advice(request, pk):
    advice = get_object_or_404(SubAllotmentAdvice, pk=pk)
    if request.method == 'POST':
        num = advice.advice_number
        advice.delete()
        messages.success(request, f'Record "{num}" deleted.')
        return redirect('index')
    return render(request, 'nia_app/confirm_delete.html', {'advice': advice})


# ─── ASA vs ADA ────────────────────────────────────────────────────────────
# ─── ASA vs ADA ────────────────────────────────────────────────────────────
def asa_vs_ada(request):
    fund = request.GET.get('fund', '')
    gaa_year = request.GET.get('gaa_year', '')
    month = request.GET.get('month', '')

    asa_qs = SubAllotmentAdvice.objects.prefetch_related('ada_receipts').order_by('date', 'advice_number')

    if fund:
        asa_qs = asa_qs.filter(advice_number__icontains=fund)
    if gaa_year:
        asa_qs = asa_qs.filter(
            Q(gaa_saro_number__icontains=f'GAA {gaa_year}') |
            Q(gaa_saro_number__icontains=f'{gaa_year} GAA')
        )
    if month:
        asa_qs = asa_qs.filter(date__month=int(month))

    def norm(s):
        return (s or '').strip().lower()

    groups = {}
    order = []

    # ── First pass: compute gaa_year for every ASA, attach its ADAs, and
    # work out the running balance. We don't decide hide_from_table yet
    # because we don't know the data-driven "current year" until we've
    # looked at every record.
    for a in asa_qs:
        key = norm(a.description)
        if key not in groups:
            groups[key] = {'label': a.description or '(No project specified)', 'asa': [], 'ada': []}
            order.append(key)
        groups[key]['asa'].append(a)
        a.asa_short = asa_short(a.advice_number)

        # Derive the GAA year from gaa_saro_number (e.g. "FY GAA 2024" -> 2024),
        # falling back to the ASA date's year, then to a 4-digit number
        # pulled out of the advice number itself.
        _gaa_from_num = None
        _num_match = re.search(r'(\d{4})', a.advice_number or '')
        if _num_match:
            _gaa_from_num = int(_num_match.group(1))
        a.gaa_year = (
            extract_gaa_year_single(a.gaa_saro_number)
            or (a.date.year if a.date else None)
            or _gaa_from_num
            or 0
        )
        a.gaa = a.gaa_year

        # Attach this ASA's own ADAs directly to it
        a.linked_ada = sorted(
            list(a.ada_receipts.all()),
            key=lambda r: (r.ada_date or date_cls.min, r.pk)
        )
        for ada in a.linked_ada:
            groups[key]['ada'].append(ada)
        # Pre-calculate balance: ASA total minus all linked ADA amounts
        a.linked_ada_balance = (a.total_amount or Decimal('0')) - sum(
            (ada.ada_amount or Decimal('0')) for ada in a.linked_ada
        )
        a.balance_is_negative = a.linked_ada_balance < 0
        a.balance_is_zero = a.linked_ada_balance == 0
        a.amount_is_negative = (a.total_amount or Decimal('0')) < 0

    # "Current year" = the latest GAA year actually present in the (filtered)
    # data, not the real-world calendar date. This means adding a newer-year
    # record (e.g. 2027) automatically moves the goalposts, and older
    # zero-balance rows from prior years get hidden.
    current_year = max((a.gaa_year for a in asa_qs if a.gaa_year), default=date_cls.today().year)

    # ── Second pass: now that current_year is known, decide what to hide ──
    for a in asa_qs:
        latest_ada_year = max(
            (ada.ada_date.year for ada in a.linked_ada if ada.ada_date),
            default=0
        )
        # Hide zero-balance rows only if no ADA is from the (data-driven) current year
        a.hide_from_table = a.balance_is_zero and latest_ada_year < current_year

    report = []
    grand_asa = Decimal('0')
    grand_ada = Decimal('0')
    for key in order:
        grp = groups[key]
        total_asa = sum((x.total_amount or Decimal('0')) for x in grp['asa'])
        ada_sorted = sorted(
            grp['ada'],
            key=lambda r: (r.ada_date or date_cls.min, r.pk)
        )
        running = Decimal('0')
        ada_rows = []
        for r in ada_sorted:
            running += (r.ada_amount or Decimal('0'))
            ada_rows.append({'rec': r, 'running_balance': total_asa - running})
        total_ada = running
        balance = total_asa - total_ada
        grand_asa += total_asa
        grand_ada += total_ada
        report.append({
            'project': grp['label'],
            'project_short': shorten_project_name(grp['label']),
            'asa_rows': grp['asa'],
            'ada_rows': ada_rows,
            'total_asa': total_asa,
            'total_ada': total_ada,
            'balance': balance,
        })

    # Build a period label similar to allotment_list, so the report header
    # (e.g. "AS OF ...") reflects the fund/year/month currently selected.
    month_name = ''
    if month:
        try:
            month_name = calendar.month_name[int(month)]
        except (ValueError, IndexError):
            month_name = ''

    if month_name and gaa_year:
        period_label = f'{month_name} {gaa_year}'
    elif gaa_year:
        period_label = f'{gaa_year}'
    else:
        period_label = 'All Records'

    # Reorganize report by year (GAA year, not ASA date year)
    from collections import defaultdict
    year_groups = defaultdict(list)
    all_years = set()

    for grp in report:
        by_year = defaultdict(list)
        for a in grp['asa_rows']:
            yr = a.gaa_year if a.gaa_year else 0
            by_year[yr].append(a)
            all_years.add(yr)
        for yr, yr_asa_rows in sorted(by_year.items()):
            year_groups[yr].append({
                'project': grp['project'],
                'project_short': grp['project_short'],
                'asa_rows': yr_asa_rows,
            })

    report_years = sorted(all_years)

    # ── Per-year subtotals (ASA, ADA, and balance) ──────────────────────────
    # Mirrors the same "skip zero-balance rows" rule the template uses when
    # it decides whether to actually render a given ASA row. Grouped by GAA
    # year to match the year buckets above.
    asa_year_totals = defaultdict(Decimal)
    ada_year_totals = defaultdict(Decimal)
    balance_year_totals = defaultdict(Decimal)

    for grp in report:
        for a in grp['asa_rows']:
            if a.balance_is_zero:
                continue
            yr = a.gaa_year if a.gaa_year else 0
            asa_year_totals[yr] += (a.total_amount or Decimal('0'))
            if a.linked_ada:
                for ada in a.linked_ada:
                    ada_year_totals[yr] += (ada.ada_amount or Decimal('0'))
                balance_year_totals[yr] += a.linked_ada_balance
            else:
                balance_year_totals[yr] += (a.total_amount or Decimal('0'))

    # Combine into a single list of dicts, one per year, in the same order
    # as report_years. Using a list-of-dicts (instead of separate dicts keyed
    # by year) means the template can loop over it directly with plain
    # attribute access — no custom template tag/filter required.
    year_summary = [
        {
            'year': yr,
            'asa_total': asa_year_totals.get(yr, Decimal('0')),
            'ada_total': ada_year_totals.get(yr, Decimal('0')),
            'balance_total': balance_year_totals.get(yr, Decimal('0')),
        }
        for yr in report_years
    ]

    return render(request, 'nia_app/asa_vs_ada.html', {
        'report': report,
        'grand_asa': grand_asa,
        'grand_ada': grand_ada,
        'grand_balance': grand_asa - grand_ada,
        'nav1_target': 'ada_received_list',
        'sof_source': 'ada',
        'active_fund': fund,
        'active_gaa_year': gaa_year,
        'active_month': month,
        'period_label': period_label,
        'cob_years': extract_years('COB'),
        'lfps_years': extract_years('LFPs'),
        'carp_years': extract_years('CARP'),
        'cob_gaa_years': extract_gaa_years('COB'),
        'lfps_gaa_years': extract_gaa_years('LFPs'),
        'carp_gaa_years': extract_gaa_years('CARP'),
        'report_years': report_years,
        'report_by_year': dict(year_groups),
        'year_summary': year_summary,
    })


# ─── Allotment Statement Views ──────────────────────────────────────────────
from .models import AllotmentStatement
from .forms import AllotmentStatementForm


def allotment_list(request):
    fund = request.GET.get('fund', '')
    year = request.GET.get('year', '')
    gaa_year = request.GET.get('gaa_year', '')
    month = request.GET.get('month', '')
    source = request.GET.get('source', 'sub')
    view_mode = request.GET.get('mode', '')

    records = SubAllotmentAdvice.objects.prefetch_related(
        'province_allotments__cis_allotments__ada_amounts', 'ada_receipts'
    ).order_by('-date')

    if fund:
        records = records.filter(advice_number__icontains=fund)
    if year:
        records = records.filter(advice_number__icontains=year)
    if gaa_year:
        records = records.filter(
            Q(gaa_saro_number__icontains=f'GAA {gaa_year}') |
            Q(gaa_saro_number__icontains=f'{gaa_year} GAA')
        )

    if month and view_mode == 'single':
        if year:
            records = records.filter(date__year=int(year), date__month=int(month))
        else:
            records = records.filter(date__month=int(month))
    elif year and month:
        records = records.filter(date__year=int(year), date__month__lte=int(month))
    elif month:
        records = records.filter(date__month__lte=int(month))

    from django.db.models import Sum
    totals = records.aggregate(grand_total=Sum('total_amount'))

    groups = {}
    group_order = []
    grand_ada_received = 0 
    for r in records:
        r.ada_received = sum((rec.ada_amount or 0) for rec in r.ada_receipts.all())
        grand_ada_received += float(r.ada_received or 0)
        for prov in r.province_allotments.all():
            prov_total = 0
            for cis in prov.cis_allotments.all():
                cis.ada_received = sum(a.amount for a in cis.ada_amounts.all())
                prov_total += cis.ada_received
            prov.ada_received = prov_total

        key = (r.description or '').strip()
        if key not in groups:
            groups[key] = {
                'description': r.description or '(No description)',
                'records': [],
                'asa_numbers': [],
                'group_total': 0,
                'group_ada_received': 0,
                'group_this_report_dec': 0,
                'group_previous_nov': 0,
                'group_ytd_obligations': 0,
                'group_balance': 0,
                'group_liq_this_dec': 0,
                'group_liq_prev_nov': 0,
                'group_total_liquidation': 0,
                'group_unobligated_allotment': 0,
                'group_unpaid_obligations': 0,
                'group_fc': 0,
            }
            group_order.append(key)
        g = groups[key]
        g['records'].append(r)
        if r.advice_number:
            g['asa_numbers'].append(r.advice_number)
        g['group_total'] += float(r.total_amount or 0)
        g['group_ada_received'] += float(r.ada_received or 0)
        g['group_this_report_dec'] += float(getattr(r, 'this_report_dec', 0) or 0)
        g['group_previous_nov'] += float(getattr(r, 'previous_nov', 0) or 0)
        g['group_ytd_obligations'] += float(getattr(r, 'ytd_obligations', 0) or 0)
        g['group_balance'] += float(getattr(r, 'balance', 0) or 0)
        g['group_liq_this_dec'] += float(getattr(r, 'liq_this_dec', 0) or 0)
        g['group_liq_prev_nov'] += float(getattr(r, 'liq_prev_nov', 0) or 0)
        g['group_total_liquidation'] += float(getattr(r, 'total_liquidation', 0) or 0)
        g['group_unobligated_allotment'] += float(getattr(r, 'unobligated_allotment', 0) or 0)
        g['group_unpaid_obligations'] += float(getattr(r, 'unpaid_obligations', 0) or 0)
        g['group_fc'] += float(getattr(r, 'fc', 0) or 0)

    grouped_records = [groups[k] for k in group_order]

    display_year = year or gaa_year
    month_name = ''
    if month:
        try:
            month_name = calendar.month_name[int(month)]
        except (ValueError, IndexError):
            month_name = ''

    if month_name and display_year:
        if view_mode == 'single':
            period_label = f'For the Month of {month_name} {display_year}'
        elif int(month) == 1:
            period_label = f'As of January {display_year}'
        else:
            period_label = f'As of January-{month_name} {display_year}'
    elif display_year:
        period_label = f'For the Period {display_year}'
    else:
        period_label = 'For the Month of December 2025'

    months_list = [(i, calendar.month_name[i]) for i in range(1, 13)]

    return render(request, 'nia_app/allotment_list.html', {
        'records': records,
        'grouped_records': grouped_records,
        'totals': totals,
        'grand_ada_received': grand_ada_received, 
        'active_fund': fund,
        'active_year': year,
        'active_gaa_year': gaa_year,
        'active_month': month,
        'view_mode': view_mode,
        'months_list': months_list,
        'period_label': period_label,
        'sof_source': source,
        'nav1_target': 'ada_received_list' if source == 'ada' else 'index',
        'cob_years':  extract_years('COB'),
        'lfps_years': extract_years('LFPs'),
        'carp_years': extract_years('CARP'),
        'cob_gaa_years': extract_gaa_years('COB'),
        'lfps_gaa_years': extract_gaa_years('LFPs'),
        'carp_gaa_years': extract_gaa_years('CARP'),
    })


def allotment_create(request):
    if request.method == 'POST':
        form = AllotmentStatementForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Allotment record saved successfully!')
            return redirect('allotment_list')
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        form = AllotmentStatementForm()
    return render(request, 'nia_app/allotment_form.html', {'form': form, 'title': 'New Allotment Record', 'action': 'Create'})


def allotment_edit(request, pk):
    record = get_object_or_404(AllotmentStatement, pk=pk)
    if request.method == 'POST':
        form = AllotmentStatementForm(request.POST, instance=record)
        if form.is_valid():
            form.save()
            messages.success(request, 'Record updated successfully!')
            return redirect('allotment_list')
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        form = AllotmentStatementForm(instance=record)
    return render(request, 'nia_app/allotment_form.html', {'form': form, 'title': 'Edit Allotment Record', 'action': 'Update'})


def allotment_delete(request, pk):
    record = get_object_or_404(AllotmentStatement, pk=pk)
    if request.method == 'POST':
        record.delete()
        messages.success(request, 'Record deleted.')
        return redirect('allotment_list')
    return render(request, 'nia_app/allotment_confirm_delete.html', {'record': record})


# ── Master Table API Views ────────────────────────────────────────
from .models import GAASAROMaster, ObjectCodeMaster, DescriptionMaster, AdviceNumberMaster, CISMaster


def api_get_gaa(request):
    items = list(GAASAROMaster.objects.values_list('id', 'value'))
    return JsonResponse({'items': [{'id': i[0], 'value': i[1]} for i in items]})


def api_get_object_codes(request):
    items = list(ObjectCodeMaster.objects.values_list('id', 'value'))
    return JsonResponse({'items': [{'id': i[0], 'value': i[1]} for i in items]})


def api_get_descriptions(request):
    items = list(DescriptionMaster.objects.values_list('id', 'value'))
    return JsonResponse({'items': [{'id': i[0], 'value': i[1]} for i in items]})


def api_get_advice_numbers(request):
    items = list(AdviceNumberMaster.objects.values_list('id', 'value'))
    return JsonResponse({'items': [{'id': i[0], 'value': i[1]} for i in items]})


def api_get_cis(request):
    province = request.GET.get('province', '')
    if province:
        items = CISMaster.objects.filter(province=province).values('id', 'cis_name')
        return JsonResponse({'items': [{'id': i['id'], 'value': i['cis_name']} for i in items]})
    else:
        items = CISMaster.objects.all().values('id', 'province', 'cis_name')
        return JsonResponse({'items': [{'id': i['id'], 'province': i['province'], 'cis_name': i['cis_name']} for i in items]})


@csrf_exempt
def api_save_item(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            table = data.get('table')
            value = data.get('value', '').strip()
            province = data.get('province', '').strip()
            if not value:
                return JsonResponse({'success': False, 'error': 'Value is required'})
            if table == 'gaa':
                obj, created = GAASAROMaster.objects.get_or_create(value=value)
            elif table == 'object_code':
                obj, created = ObjectCodeMaster.objects.get_or_create(value=value)
            elif table == 'description':
                obj, created = DescriptionMaster.objects.get_or_create(value=value)
            elif table == 'advice_number':
                obj, created = AdviceNumberMaster.objects.get_or_create(value=value)
            elif table == 'cis':
                if not province:
                    return JsonResponse({'success': False, 'error': 'Province is required for CIS'})
                obj, created = CISMaster.objects.get_or_create(province=province, cis_name=value)
            else:
                return JsonResponse({'success': False, 'error': 'Unknown table'})
            return JsonResponse({'success': True, 'id': obj.id, 'value': value, 'created': created})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'POST required'})


def api_get_suballotment_records(request):
    return JsonResponse({'records': []})


def master_lists(request):
    return render(request, 'nia_app/master_lists.html')


@csrf_exempt
def api_delete_item(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            table = data.get('table')
            item_id = data.get('id')
            if table == 'gaa':
                GAASAROMaster.objects.filter(id=item_id).delete()
            elif table == 'object_code':
                ObjectCodeMaster.objects.filter(id=item_id).delete()
            elif table == 'description':
                DescriptionMaster.objects.filter(id=item_id).delete()
            elif table == 'advice_number':
                AdviceNumberMaster.objects.filter(id=item_id).delete()
            elif table == 'cis':
                CISMaster.objects.filter(id=item_id).delete()
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'POST required'})


ITEMS = ['CIVIL WORKS/CONTRACT WORKS - (CW)', 'FORCE ACCOUNT WORKS/ADMIN WORKS - (FAW)',
         'INSTITUTIONAL DEVELOPMENT PROGRAM - (IDP)', 'CONSTRUCTION SURVEY - (CS)',
         'PARCELLARY MAP - (PM)', 'FIELD SUPERVISORY SUPPORT MONITORING - (FSSM)',
         'RIGHT OF WAY - (ROW)', 'SOCIAL ENVIRONMENTAL IMPACT ASSESSMENT - (ENVI)', 'TOTAL']


def province_table(request, office, province):
    asa_number = request.GET.get('asa', '')
    advice = SubAllotmentAdvice.objects.filter(advice_number=asa_number).first()
    return render(request, 'nia_app/province_table.html', {
        'office': office,
        'province': province,
        'items': ITEMS,
        'advice': advice,
        'asa_number': asa_number,
        'cob_years': extract_years('COB'),
        'lfps_years': extract_years('LFPs'),
        'carp_years': extract_years('CARP'),
        'cob_gaa_years': extract_gaa_years('COB'),
        'lfps_gaa_years': extract_gaa_years('LFPs'),
        'carp_gaa_years': extract_gaa_years('CARP'),
    })


@csrf_exempt
def save_province_table(request):
    if request.method == 'POST':
        try:
            body = json.loads(request.body)
            if body.get('delete'):
                advice_pk = body.get('advice_pk')
                office = body.get('office')
                province = body.get('province')
                ProgramOfWork.objects.filter(
                    advice_id=advice_pk, office=office, province=province
                ).delete()
                return JsonResponse({'ok': True})
            advice_pk = body.get('advice_pk')
            office = body.get('office')
            province = body.get('province')
            rows = body.get('data', [])
            advice = SubAllotmentAdvice.objects.get(pk=advice_pk)
            pow_record, _ = ProgramOfWork.objects.update_or_create(
                advice=advice, office=office, province=province,
            )
            for idx, row in enumerate(rows):
                item = row.get('item')
                values = row.get('values', [])
                if item == 'TOTAL':
                    continue
                ProgramOfWorkItem.objects.update_or_create(
                    program=pow_record, item=item,
                    defaults={
                        'pow_amount': values[0] or 0,
                        'imo_amount': values[1] or 0,
                        'mo_amount': values[2] or 0,
                        'order': idx,
                    }
                )
            return JsonResponse({'ok': True})
        except SubAllotmentAdvice.DoesNotExist:
            return JsonResponse({'ok': False, 'error': 'Advice not found'})
        except Exception as e:
            return JsonResponse({'ok': False, 'error': str(e)})
    return JsonResponse({'ok': False, 'error': 'Invalid method'})


@login_required
def dashboard(request):
    return render(request, "nia_app/dashboard.html")


# ── ADA Received Views ────────────────────────────────────────────
from .models import AdaReceived, AdaReceivedCIS
from .forms import AdaReceivedForm


def _save_cis_amounts(ada, request):
    """Persist per-row 'Amount to Apply' values from the CIS Breakdown table."""
    try:
        payload = json.loads(request.POST.get('cis_amounts_json', '[]'))
    except json.JSONDecodeError:
        payload = []
    ada.cis_amounts.all().delete()
    for item in payload:
        cis_id = item.get('cis_id')
        amount = item.get('amount')
        if not cis_id or not amount:
            continue
        try:
            cis_obj = CISAllotment.objects.get(pk=cis_id)
        except CISAllotment.DoesNotExist:
            continue
        AdaReceivedCIS.objects.create(ada=ada, cis_allotment=cis_obj, amount=amount)


def ada_received_list(request):
    fund = request.GET.get('fund', '')
    year = request.GET.get('year', '')
    month = request.GET.get('month', '')
    records = AdaReceived.objects.select_related('advice').all()
    if fund:
        records = records.filter(fund=fund)
    if year:
        records = records.filter(ada_date__year=year)
    if month:
        records = records.filter(ada_date__month=int(month))
    total = sum(r.ada_amount for r in records)
    return render(request, 'nia_app/ada_received_list.html', {
        'records': records,
        'total': total,
        'active_fund': fund,
        'active_year': year,
        'active_month': month,
        'nav1_target': 'ada_received_list',
        'cob_years':  extract_ada_years('COB'),
        'lfps_years': extract_ada_years('LFPs'),
        'carp_years': extract_ada_years('CARP'),
        'cob_gaa_years': extract_gaa_years('COB'),
        'lfps_gaa_years': extract_gaa_years('LFPs'),
        'carp_gaa_years': extract_gaa_years('CARP'),
        'sof_source': 'ada',
    })


def ada_received_create(request):
    fund = request.GET.get('fund', '')
    if request.method == 'POST':
        form = AdaReceivedForm(request.POST)
        if form.is_valid():
            ada = form.save(commit=False)
            try:
                payload = json.loads(request.POST.get('cis_amounts_json', '[]'))
                ada.ada_amount = sum(float(item.get('amount', 0)) for item in payload)
            except (json.JSONDecodeError, ValueError):
                ada.ada_amount = 0
            ada.save()
            _save_cis_amounts(ada, request)
            messages.success(request, 'ADA Received record saved successfully!')
            return redirect('ada_received_list')
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        form = AdaReceivedForm(initial={'fund': fund})
    return render(request, 'nia_app/ada_received_form.html', {
        'form': form, 'title': 'New ADA Received', 'action': 'Create',
        'nav1_target': 'ada_received_list',
        'sof_source': 'ada',
        'cob_years':  extract_ada_years('COB'),
        'lfps_years': extract_ada_years('LFPs'),
        'carp_years': extract_ada_years('CARP'),
        'cob_gaa_years': extract_gaa_years('COB'),
        'lfps_gaa_years': extract_gaa_years('LFPs'),
        'carp_gaa_years': extract_gaa_years('CARP'),
    })


def ada_received_edit(request, pk):
    record = get_object_or_404(AdaReceived, pk=pk)
    if request.method == 'POST':
        form = AdaReceivedForm(request.POST, instance=record)
        if form.is_valid():
            ada = form.save(commit=False)
            try:
                payload = json.loads(request.POST.get('cis_amounts_json', '[]'))
                ada.ada_amount = sum(float(item.get('amount', 0)) for item in payload)
            except (json.JSONDecodeError, ValueError):
                ada.ada_amount = 0
            ada.save()
            _save_cis_amounts(ada, request)
            messages.success(request, 'Record updated successfully!')
            return redirect('ada_received_list')
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        # Pre-fill the CIS amounts from previously saved AdaReceivedCIS rows
        saved_items = AdaReceivedCIS.objects.filter(ada=record)
        payload = []
        for item in saved_items:
            cis_id = getattr(item, 'cis_allotment_id', None) or getattr(item, 'cis_id', None)
            if cis_id is None and hasattr(item, 'cis_allotment'):
                cis_id = item.cis_allotment.id if item.cis_allotment else None
            payload.append({
                'cis_id': str(cis_id) if cis_id else '',
                'amount': str(item.amount) if hasattr(item, 'amount') else '0.00',
            })
        cis_json_string = json.dumps(payload)
        form = AdaReceivedForm(instance=record, initial={'cis_amounts_json': cis_json_string})

    return render(request, 'nia_app/ada_received_form.html', {
        'form': form, 'title': 'Edit ADA Received', 'action': 'Update',
        'nav1_target': 'ada_received_list',
        'sof_source': 'ada',
        'cob_years':  extract_ada_years('COB'),
        'lfps_years': extract_ada_years('LFPs'),
        'carp_years': extract_ada_years('CARP'),
        'cob_gaa_years': extract_gaa_years('COB'),
        'lfps_gaa_years': extract_gaa_years('LFPs'),
        'carp_gaa_years': extract_gaa_years('CARP'),
        'saved_cis_json': cis_json_string if request.method == 'GET' else '[]',
    })


def ada_received_delete(request, pk):
    record = get_object_or_404(AdaReceived, pk=pk)
    if request.method == 'POST':
        record.delete()
        messages.success(request, 'Record deleted.')
        return redirect('ada_received_list')
    return render(request, 'nia_app/ada_received_confirm_delete.html', {
        'record': record, 'nav1_target': 'ada_received_list',
        'sof_source': 'ada',
    })


def _post_login_redirect(user):
    if user.is_staff or user.is_superuser:
        return reverse("admin_dashboard")
    return reverse("dashboard")


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_post_login_redirect(request.user))

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        role = request.POST.get("role", "user")
        remember = request.POST.get("remember")

        account = User.objects.filter(username=username).first()

        if account is None or not account.check_password(password):
            return render(request, "nia_app/login.html", {"error": "Invalid username or password."})

        if not account.is_active:
            return render(request, "nia_app/login.html", {"error": "Your account is pending admin approval."})

        account_is_admin = account.is_staff or account.is_superuser

        if role == "admin" and not account_is_admin:
            return render(request, "nia_app/login.html", {"error": "This account does not have Admin access."})
        if role == "user" and account_is_admin:
            return render(request, "nia_app/login.html", {"error": "This is an Admin account. Please select Admin above."})

        account.backend = "django.contrib.auth.backends.ModelBackend"
        auth_login(request, account)
        if not remember:
            request.session.set_expiry(0)

        return redirect(_post_login_redirect(account))

    return render(request, "nia_app/login.html")


def register_view(request):
    if request.method == "POST":
        is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"

        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm", "")
        role = request.POST.get("role", "user")

        def fail(message):
            if is_ajax:
                return JsonResponse({"ok": False, "error": message})
            return render(request, "nia_app/register.html", {"error": message})

        if not username or not password:
            return fail("Username and password are required.")
        if password != confirm:
            return fail("Passwords do not match.")
        if User.objects.filter(username=username).exists():
            return fail("That username is already taken.")

        user = User.objects.create_user(username=username, email=email, password=password)
        user.is_active = False  # pending admin approval
        if role == "admin":
            user.is_staff = True
        user.save()

        request.session["pending_user_id"] = user.id
        request.session["pending_username"] = user.username

        if is_ajax:
            return JsonResponse({"ok": True, "username": user.username})

        messages.success(request, "Account created. An admin must approve your account before you can sign in.")
        return redirect("login")

    return render(request, "nia_app/register.html")

def registration_status(request):
    user_id = request.session.get("pending_user_id")
    if not user_id:
        return JsonResponse({"approved": False, "exists": False})

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        request.session.pop("pending_user_id", None)
        request.session.pop("pending_username", None)
        return JsonResponse({"approved": False, "exists": False})

    if user.is_active:
        request.session.pop("pending_user_id", None)
        request.session.pop("pending_username", None)
        return JsonResponse({"approved": True})

    return JsonResponse({"approved": False, "exists": True})


@login_required
def user_dashboard(request):
    return render(request, "nia_app/user_dashboard.html")


@login_required
def admin_dashboard(request):
    if not (request.user.is_staff or request.user.is_superuser):
        return redirect("user_dashboard")

    pending_users = User.objects.filter(is_active=False).order_by("-date_joined")
    users = User.objects.filter(is_active=True).exclude(id=request.user.id).order_by("username")

    return render(request, "nia_app/admin_dashboard.html", {
        "users": users,
        "pending_users": pending_users,
    })


@login_required
@require_POST
def admin_change_password(request, user_id):
    if not (request.user.is_staff or request.user.is_superuser):
        return redirect("user_dashboard")

    target_user = get_object_or_404(User, id=user_id)

    if target_user.id == request.user.id:
        messages.error(request, "You can't change your own password from this panel. Use your account settings instead.")
        return redirect("admin_dashboard")

    new_password = request.POST.get("new_password", "")
    confirm_password = request.POST.get("confirm_password", "")

    if not new_password or new_password != confirm_password:
        messages.error(request, "Passwords do not match or are empty.")
        return redirect("admin_dashboard")

    if len(new_password) < 8:
        messages.error(request, "Password must be at least 8 characters long.")
        return redirect("admin_dashboard")

    target_user.password = make_password(new_password)
    target_user.save()

    messages.success(request, f"Password updated for {target_user.username}.")
    return redirect("admin_dashboard")


@login_required
@require_POST
def admin_delete_user(request, user_id):
    if not (request.user.is_staff or request.user.is_superuser):
        return redirect("user_dashboard")

    target_user = get_object_or_404(User, id=user_id)

    # Prevent an admin from deleting their own account through this panel
    if target_user.id == request.user.id:
        messages.error(request, "You cannot delete your own account here.")
        return redirect("admin_dashboard")

    username = target_user.username
    target_user.delete()

    messages.success(request, f"Account '{username}' has been deleted.")
    return redirect("admin_dashboard")


def logout_view(request):
    auth_logout(request)
    return redirect("login")

@login_required
@require_POST
def change_own_password(request):
    current_password = request.POST.get("current_password", "")
    new_password = request.POST.get("new_password", "")
    confirm_password = request.POST.get("confirm_password", "")

    if not request.user.check_password(current_password):
        messages.error(request, "Your current password is incorrect.")
        return redirect("admin_dashboard")

    if not new_password or new_password != confirm_password:
        messages.error(request, "New passwords do not match or are empty.")
        return redirect("admin_dashboard")

    if len(new_password) < 8:
        messages.error(request, "Password must be at least 8 characters long.")
        return redirect("admin_dashboard")

    request.user.set_password(new_password)
    request.user.save()
    update_session_auth_hash(request, request.user)  # keeps you logged in

    messages.success(request, "Your password has been updated.")
    return redirect("admin_dashboard")

@login_required
@require_POST
def delete_own_account(request):
    current_password = request.POST.get("current_password", "")

    if not request.user.check_password(current_password):
        messages.error(request, "Incorrect password. Account not deleted.")
        return redirect("admin_dashboard")

    username = request.user.username
    request.user.delete()
    auth_logout(request)

    messages.success(request, f"Account '{username}' has been deleted.")
    return redirect("login")


@login_required
@require_POST
def approve_user(request, user_id):
    if not (request.user.is_staff or request.user.is_superuser):
        return redirect("user_dashboard")

    target_user = get_object_or_404(User, id=user_id)
    target_user.is_active = True
    target_user.save()

    messages.success(request, f"Account '{target_user.username}' approved.")
    return redirect("admin_dashboard")


@login_required
@require_POST
def reject_user(request, user_id):
    if not (request.user.is_staff or request.user.is_superuser):
        return redirect("user_dashboard")

    target_user = get_object_or_404(User, id=user_id)
    username = target_user.username
    target_user.delete()

    messages.success(request, f"Registration request for '{username}' was rejected.")
    return redirect("admin_dashboard")