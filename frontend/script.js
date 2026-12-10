
// =================================
// SEEK SEARCH ENGINE - FRONTEND
// =================================

// Get search elements
const searchInput = document.querySelector("#searchInput");
const searchButton = document.querySelector("#searchButton");
const suggestions = document.querySelectorAll(".suggestion");

// Handle search
function performSearch(query) {
    query = query.trim();

    if (query === "") {
        alert("Please enter something to search!");
        return;
    }

    const selectedMode = document.querySelector(
        'input[name="searchMode"]:checked'
    );

    const mode = selectedMode ? selectedMode.value : "keyword";

    alert(
        `Searching for: ${query}\nSearch Mode: ${mode}\n\nBackend integration will be added soon!`
    );
}

// Search button click
if (searchButton) {
    searchButton.addEventListener("click", () => {
        performSearch(searchInput.value);
    });
}

// Search when Enter is pressed
if (searchInput) {
    searchInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
            performSearch(searchInput.value);
        }
    });
}

// Popular search buttons
suggestions.forEach((button) => {
    button.addEventListener("click", () => {
        searchInput.value = button.textContent.trim();
        performSearch(searchInput.value);
    });
});
