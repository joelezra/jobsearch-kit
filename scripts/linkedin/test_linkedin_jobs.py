"""Test parsers with representative LinkedIn HTML fixtures."""
import sys
sys.path.insert(0, "/home/claude")
from linkedin_jobs import LinkedInScraper, Job, _parse_salary

SEARCH_HTML = """
<li>
  <div class="base-card relative w-full hover:no-underline focus:no-underline base-card--link base-search-card base-search-card--link job-search-card"
       data-entity-urn="urn:li:jobPosting:4263265255"
       data-tracking-id="jobs-search-results">
    <a class="base-card__full-link absolute top-0 right-0 bottom-0 left-0 p-0 z-[2]"
       href="https://sg.linkedin.com/jobs/view/ai-agent-engineer-at-manus-ai-4263265255?trk=foo">
      <span class="sr-only">AI Agent Engineer</span>
    </a>
    <h3 class="base-search-card__title">AI Agent Engineer</h3>
    <h4 class="base-search-card__subtitle">
      <a class="hidden-nested-link" href="https://sg.linkedin.com/company/manus-ai">Manus AI</a>
    </h4>
    <span class="job-search-card__location">Singapore, Singapore</span>
    <time class="job-search-card__listdate" datetime="2026-04-20">3 days ago</time>
  </div>
</li>
<li>
  <div class="base-card job-search-card"
       data-entity-urn="urn:li:jobPosting:4361795500">
    <a class="base-card__full-link"
       href="https://sg.linkedin.com/jobs/view/ai-agent-engineer-manus-at-meta-4361795500">x</a>
    <h3 class="base-search-card__title">AI Agent Engineer, Manus</h3>
    <h4 class="base-search-card__subtitle"><a class="hidden-nested-link">Meta</a></h4>
    <span class="job-search-card__location">Singapore</span>
    <time datetime="2026-04-18">5 days ago</time>
  </div>
</li>
"""

DETAIL_HTML = """
<section>
  <div class="show-more-less-html__markup show-more-less-html__markup--clamp-after-5">
    <strong>About the role</strong><br>
    We're looking for an AI Agent Engineer to build production multi-agent systems using LangGraph and custom orchestration. You will own the full lifecycle from research prototypes to high-availability production services.
  </div>
  <ul class="description__job-criteria-list">
    <li class="description__job-criteria-item">
      <h3 class="description__job-criteria-subheader">Seniority level</h3>
      <span class="description__job-criteria-text">Mid-Senior level</span>
    </li>
    <li class="description__job-criteria-item">
      <h3 class="description__job-criteria-subheader">Employment type</h3>
      <span class="description__job-criteria-text">Full-time</span>
    </li>
    <li class="description__job-criteria-item">
      <h3 class="description__job-criteria-subheader">Job function</h3>
      <span class="description__job-criteria-text">Engineering, Information Technology</span>
    </li>
    <li class="description__job-criteria-item">
      <h3 class="description__job-criteria-subheader">Industries</h3>
      <span class="description__job-criteria-text">Software Development</span>
    </li>
  </ul>
  <div class="compensation__salary-range">S$8,000 - S$12,000/month</div>
  <span class="num-applicants__caption">Over 200 applicants</span>
</section>
"""

def test_search_parser():
    jobs = LinkedInScraper._parse_search(SEARCH_HTML)
    assert len(jobs) == 2, f"expected 2, got {len(jobs)}"
    j1, j2 = jobs
    assert j1.id == "4263265255"
    assert j1.title == "AI Agent Engineer"
    assert j1.company == "Manus AI"
    assert j1.location == "Singapore, Singapore"
    assert j1.link and "manus-ai" in j1.link and "?" not in j1.link
    assert j1.posted_at == "2026-04-20"
    assert j2.company == "Meta"
    print("✓ search parser")

def test_detail_parser():
    j = Job(id="123")
    LinkedInScraper._parse_detail(DETAIL_HTML, j)
    assert j.description and "multi-agent systems" in j.description
    assert j.seniority == "Mid-Senior level"
    assert j.employment_type == "Full-time"
    assert j.job_function and "Engineering" in j.job_function
    assert j.industries == "Software Development"
    assert j.salary_raw and "8,000" in j.salary_raw
    assert j.salary_min == 8000.0, f"salary_min={j.salary_min}"
    assert j.salary_max == 12000.0, f"salary_max={j.salary_max}"
    assert j.salary_currency == "SGD", f"currency={j.salary_currency}"
    assert j.salary_period == "monthly", f"period={j.salary_period}"
    assert j.applicants and "200" in j.applicants
    print("✓ detail parser")

def test_salary_edge_cases():
    cases = [
        ("$120,000 - $180,000/year", "USD", 120000.0, 180000.0, "yearly"),
        ("SGD 6,000 per month",      "SGD",   6000.0, None,     "monthly"),
        ("S$45/hr",                   "SGD",     45.0, None,     "hourly"),
        ("MYR 10000 - MYR 15000",    "MYR",  10000.0, 15000.0,  None),
    ]
    for raw, cur, mn, mx, per in cases:
        j = Job(id="x", salary_raw=raw)
        _parse_salary(j)
        assert j.salary_currency == cur, f"{raw} -> cur {j.salary_currency}"
        assert j.salary_min == mn,        f"{raw} -> min {j.salary_min}"
        assert j.salary_max == mx,        f"{raw} -> max {j.salary_max}"
        assert j.salary_period == per,    f"{raw} -> per {j.salary_period}"
    print("✓ salary parsing edge cases")

if __name__ == "__main__":
    test_search_parser()
    test_detail_parser()
    test_salary_edge_cases()
    print("\nall tests passed")
