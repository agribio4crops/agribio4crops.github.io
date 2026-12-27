(() => {
  const q = document.querySelector('[data-publication-search]');
  const category = document.querySelector('[data-publication-category]');
  const year = document.querySelector('[data-publication-year]');
  const list = [...document.querySelectorAll('[data-publication]')];
  const count = document.querySelector('[data-publication-count]');
  function filter() {
    const terms = q?.value.toLowerCase().trim().split(/\s+/).filter(Boolean) || [];
    let n = 0;
    for (const item of list) {
      const show = terms.every(t => item.textContent.toLowerCase().includes(t)) && (!category?.value || category.value === item.dataset.category) && (!year?.value || year.value === item.dataset.year);
      item.hidden = !show; if (show) n++;
    }
    if (count) count.textContent = n + (n === 1 ? ' publication' : ' publications');
  }
  q?.addEventListener('input',filter); category?.addEventListener('change',filter); year?.addEventListener('change',filter); filter();
  for(const img of document.querySelectorAll('.research-photo')) {
    const loaded=()=>img.classList.add('loaded');
    img.addEventListener('load',loaded); img.addEventListener('error',()=>img.remove());
    if(img.complete && img.naturalWidth) loaded();
  }
})();
