
def calculate_vmi_from_measures(measures):
    def ad_to_numeric(ad):
        return 0 if ad == "M" else 10

    biztosito_scores = []
    tamogato_scores = []

    biztosito_count = 0
    tamogato_count = 0

    for m in measures:
        tipus = m["type"]  # "Biztosító" vagy "Támogató"
        if not tipus:
            continue
        ad = m["ad"]
        score = ad_to_numeric(ad)

        if tipus == "Biztosító":
            if ad == "M":
                biztosito_count += 1
            biztosito_scores.append(score)
        else:
            if ad == "M":
                tamogato_count += 1
            tamogato_scores.append(score)


    avg_b = sum(biztosito_scores) / len(biztosito_scores) if biztosito_scores else 0
    avg_t = sum(tamogato_scores) / len(tamogato_scores) if tamogato_scores else 0

    vmi = 100 - (avg_b + avg_t)


    return {
        "vmi": vmi,
        "avg_biztosito": avg_b,
        "avg_tamogato": avg_t,
        "count_biztosito": biztosito_count,
        "count_tamogato": tamogato_count
    }