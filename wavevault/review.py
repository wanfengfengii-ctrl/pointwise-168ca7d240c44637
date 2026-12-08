from .samples import summarize_samples


def review(rows):
    result = []
    for key, raw in rows:
        count, peak_to_peak = summarize_samples(raw)
        result.append({'key': key, 'count': count, 'peak_to_peak': peak_to_peak})
    return result
