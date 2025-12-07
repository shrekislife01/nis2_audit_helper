from datetime import date
import json
from django.shortcuts import render, redirect
from django.http import Http404, HttpResponse
from django.template import loader
from django.views.decorators.http import require_http_methods
from django.core.serializers.json import DjangoJSONEncoder

from core_app.python_helpers.szeki_helpers import calculate_vmi_from_measures

from .python_helpers.neo4j_helpers import (
                                            get_categories_with_measures
                                            ,create_audit_cypher, run_cypher
                                            ,get_all_audits
                                            ,get_audit_by_id
                                            ,load_audit_measures
                                            ,update_audit_vmi
                                            ,generate_offers
                                            )

def core(request):
    template = loader.get_template('test.html')
    return HttpResponse(template.render())

@require_http_methods(["GET", "POST"])
def audit_upload(request):
    if request.method == "POST":
        uploader = request.POST.get("uploader")
        audit_name = request.POST.get("name")
        selected_measures = request.POST.getlist("measures")


        cypher = create_audit_cypher(audit_name, uploader, selected_measures)


        #print(f'cypher_code: {cypher}') 
        run_cypher(cypher)
        return redirect("audits_list")

    categories = get_categories_with_measures()
    return render(request, "audit_upload.html", {"categories": categories})

def audits_list(request):
    audits = get_all_audits()
    for audit in audits:
        audit['uploaded_at'] = audit['uploaded_at'].strftime('%Y-%m-%d')
    audits_json = json.dumps(audits)
    return render(request, 'audits_list.html', {"audits": json.loads(audits_json)})

def audit_detail(request, audit_id):
    record = get_audit_by_id(audit_id)
    if not record:
        raise Http404("Audit nem található")

    audit_node = record["a"]
    measures = record["measures"]
    categories = record["categories"]

    audit = dict(audit_node)
    audit["uploaded_at"] = audit["uploaded_at"].strftime("%Y-%m-%d")


    # ---- Kategorizálás ----
    categorized = {}
    total_measures = 0

    for m, cat in zip(measures, categories):
        if not m:
            continue

        m_dict = dict(m)

        m_id = m_dict.get("id", "ISMERETLEN")
        m_name = m_dict.get("name", "")
        m_tipus = m_dict.get("tipus", "")

        if cat not in categorized:
            categorized[cat] = []

        categorized[cat].append({
            "id": m_id,
            "name": m_name,
            "tipus": m_tipus
        })

        total_measures += 1

    context = {
        "audit": audit,
        "categorized_measures": categorized,
        "total_measures": total_measures
    }

    return render(request, "audit_detail.html", context)

def audit_evaluate(request, audit_id):
    
    measures = load_audit_measures(audit_id)
    if not measures:
        raise Http404("Audit nem található")

    vmi_result = calculate_vmi_from_measures(measures)

    update_audit_vmi(audit_id, vmi_result)

    # Visszairányítás ugyanarra az oldalra
    return redirect("audit_detail", audit_id=audit_id)

def offer_generation_view(request, audit_id):
    try:
        offers = generate_offers(audit_id)
    except Exception as e:
        print("Offer generation error:", e)
        raise Http404("Offer generation failed")

    return render(request, "offer_generate.html", {
        "audit_id": audit_id,
        "offers": offers,
    })