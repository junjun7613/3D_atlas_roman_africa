// The literature of a building or a site (literature/literature.json in its folder, by way of site.json), shared by the
// detail map (site.html) and the 3D models. LIT.html(list) → the section, "" when there is none. Needs esc().
const LIT = {
  html(list) {
    if (!list?.length) return "";
    const link = (u, t) => `<a style="color:var(--accent)" href="${esc(u)}" target="_blank" rel="noopener">${esc(t)} ↗</a>`;
    return `<h2>関連文献（${list.length}件）</h2>` + list.map(i => {
      const links = [i.doi && link(`https://doi.org/${i.doi}`, `doi:${i.doi}`), i.url && link(i.url, i.url_label || "リンク"), i.file && link(`data/${i.file}`, "本文を開く")].filter(Boolean);
      return `<div class="lit" style="margin:7px 0;font-size:12.5px;line-height:1.55">${esc(i.cite)}${i.pages ? `<br>該当箇所：${esc(i.pages)}` : ""}${i.about ? `<br><span style="color:var(--muted)">${esc(i.about)}</span>` : ""}
        ${links.length ? `<br>${links.join(" · ")}` : ""}${i.rights ? `<br><span style="color:var(--muted);font-size:11px">権利：${esc(i.rights === "Public domain" ? "パブリックドメイン" : i.rights === "Permission" ? "権利者の許可による" : i.rights)}${i.rights_note ? `（${esc(i.rights_note)}）` : ""}</span>` : ""}</div>`;
    }).join("");
  },
};
