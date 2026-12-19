PHASES = {
    "Preparing inputs": ("Inputs", "#6354bf", "records"),
    "Idle": ("Idle", "#63758d", "seconds"),
    "Steady": ("Steady", "#2465c5", "seconds"),
    "Spike": ("Spike", "#bc570c", "seconds"),
    "Collecting responses": ("Results", "#087b68", "responses"),
}


def show_progress(status, phase, completed, total):
    index = list(PHASES).index(phase)
    _, color, unit = PHASES[phase]
    # Each stage occupies one segment. Input generation and response time vary.
    percent = (index + completed / total) * 100 / len(PHASES)
    labels = []
    for position, (label, _, _) in enumerate(PHASES.values()):
        state = "done" if position < index else "active" if position == index else ""
        labels.append(f'<span class="{state}">{label}</span>')
    status.markdown(f"""
<section class="run-progress" style="--phase:{color}" aria-live="polite">
  <div><strong>{phase}</strong><span>{completed:,} / {total:,} {unit}</span></div>
  <div class="track" role="progressbar" aria-label="Test stages" aria-valuenow="{percent:.1f}">
    <div style="width:{percent:.2f}%"></div>
  </div>
  <div class="stages">{''.join(labels)}</div>
</section>""", unsafe_allow_html=True)
