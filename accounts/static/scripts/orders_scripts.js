document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.fv-delivery-fill[data-pct]').forEach((bar) => {
        const pct = Number(bar.dataset.pct);
        if (Number.isFinite(pct)) {
            bar.style.width = `${Math.max(0, Math.min(100, pct))}%`;
        }
    });

    document.querySelectorAll('[data-confirm]').forEach((el) => {
        el.addEventListener('click', (e) => {
            if (!window.confirm(el.dataset.confirm)) {
                e.preventDefault();
            }
        });
    });
});
