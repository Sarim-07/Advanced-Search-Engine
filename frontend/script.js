
// ========================================
// CRAFTSCOPE — FRONTEND INTERACTIONS
// ========================================

const searchForm = document.getElementById("searchForm");
const searchInput = document.getElementById("searchInput");
const searchMode = document.getElementById("searchMode");
const searchMessage = document.getElementById("searchMessage");

function showMessage(message) {
    searchMessage.textContent = message;
    searchMessage.classList.add("show");
}

function performSearch(query) {
    const cleanQuery = query.trim();

    if (!cleanQuery) {
        showMessage("Please enter something to search.");
        return;
    }

    const mode = searchMode.value;

    showMessage(
        `Searching "${cleanQuery}" using ${mode} mode. Backend connection is pending.`
    );

    console.log("CRAFTSCOPE SEARCH");
    console.log("Query:", cleanQuery);
    console.log("Mode:", mode);
}

searchForm.addEventListener("submit", function (event) {
    event.preventDefault();
    performSearch(searchInput.value);
});

// Popular search suggestions

document.querySelectorAll(".suggestion").forEach(function (button) {
    button.addEventListener("click", function () {
        const query = button.dataset.query;

        searchInput.value = query;
        searchInput.focus();

        performSearch(query);
    });
});

// Hide the previous message when typing

searchInput.addEventListener("input", function () {
    searchMessage.classList.remove("show");
});

