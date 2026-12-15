
// ========================================
// CRAFTSCOPE — FRONTEND INTERACTIONS
// ========================================

const searchForm = document.getElementById("searchForm");
const searchInput = document.getElementById("searchInput");
const searchMode = document.getElementById("searchMode");
const searchMessage = document.getElementById("searchMessage");

// Show a message below the search bar
function showMessage(message) {
    searchMessage.textContent = message;
    searchMessage.classList.add("show");
}

// Navigate to the results page
function performSearch(query) {
    const cleanQuery = query.trim();

    if (!cleanQuery) {
        showMessage("Please enter something to search.");
        return;
    }

    // Semantic search is not available yet.
    const requestedMode = searchMode.value;
    const mode = requestedMode === "semantic" ? "keyword" : requestedMode;

    // Show a sample-data notice on the homepage.
    if (window.CRAFT_CONFIG && window.CRAFT_CONFIG.USE_MOCK) {
        showMessage("Using sample data for testing. Actual backend integration is pending.");
    }

    // Open the results page with the search query.
    const url = "search.html?q=" + encodeURIComponent(cleanQuery) +
                "&mode=" + encodeURIComponent(mode);

    window.location.href = url;
}

// Handle search form submission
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
