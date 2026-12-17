/* Add-content page: manual form, JSON file or text file. */
(function () {
  const api = window.CraftApi;
  const $ = (id) => document.getElementById(id);
  const status = $("addStatus");

  async function send(form, kind, getBody) {
    const button = form.querySelector("button");
    button.disabled = true;
    status.textContent = "Adding…";
    try {
      const r = await api.addContent(kind, await getBody());
      status.textContent = "Added " + r.count + (r.count === 1 ? " post" : " posts") + " in " + r.seconds + " s. You can search for it now.";
      form.reset();
    } catch (e) {
      status.textContent = "Not added: " + e.message;
    }
    button.disabled = false;
    status.scrollIntoView({ block: "nearest" });
  }

  $("manualForm").addEventListener("submit", (e) => {
    e.preventDefault();
    send(e.target, "manual", () => ({ title: $("title").value, body: $("body").value, tags: $("tags").value }));
  });

  $("fileForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const file = $("file").files[0];
    send(e.target, /\.jsonl?$/i.test(file.name) ? "json" : "text", () => file.text());
  });
})();
