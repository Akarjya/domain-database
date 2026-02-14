/**
 * Domain Database - Frontend JavaScript
 * Handles all UI interactions, API calls, and state management
 */

// ============== State Management ==============
const state = {
    currentPage: 1,
    perPage: 100,
    totalPages: 0,
    totalDomains: 0,
    extensions: [],
    filesToImport: [],
    isLoading: false,
    // Selection state
    selectedDomains: [],       // Array of selected domain objects
    currentDomains: [],        // Current page domains for reference
    // Extension filter state
    extensionSearchTerm: '',   // Extension filter search term
    activeExtensionTab: 'include',  // 'include' or 'exclude'
    includeExtensions: [],     // Extensions to include
    excludeExtensions: []      // Extensions to exclude
};

// ============== Initialization ==============
document.addEventListener('DOMContentLoaded', () => {
    initializeDarkMode();
    loadExtensions();
    loadStats();
    loadDomains();
    setupEventListeners();
});

function setupEventListeners() {
    // Search on Enter key
    document.getElementById('search-input').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') applyFilters();
    });
    
    // Sort change
    document.getElementById('sort-by').addEventListener('change', applyFilters);
    document.getElementById('sort-order').addEventListener('change', applyFilters);
    
    // File input
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    
    dropZone.addEventListener('click', () => fileInput.click());
    
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });
    
    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('dragover');
    });
    
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');
        handleFiles(e.dataTransfer.files);
    });
    
    fileInput.addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });
    
    // Manual date toggle
    document.getElementById('use-manual-date').addEventListener('change', (e) => {
        document.getElementById('manual-date').disabled = !e.target.checked;
    });
}

// ============== Dark Mode ==============
function initializeDarkMode() {
    const isDark = localStorage.getItem('darkMode') === 'true' || 
        (!localStorage.getItem('darkMode') && window.matchMedia('(prefers-color-scheme: dark)').matches);
    
    if (isDark) {
        document.documentElement.classList.add('dark');
    }
}

function toggleDarkMode() {
    const isDark = document.documentElement.classList.toggle('dark');
    localStorage.setItem('darkMode', isDark);
}

// ============== API Calls ==============
async function fetchAPI(endpoint, options = {}) {
    try {
        const response = await fetch(endpoint, options);
        const data = await response.json();
        return data;
    } catch (error) {
        console.error('API Error:', error);
        showToast('API Error: ' + error.message, 'error');
        return null;
    }
}

// ============== Load Extensions ==============
async function loadExtensions() {
    const data = await fetchAPI('/api/extensions');
    
    if (data && data.success) {
        state.extensions = data.data;
        renderExtensionFilters();
    }
}

function renderExtensionFilters(searchTerm = '') {
    const isInclude = state.activeExtensionTab === 'include';
    const containerId = isInclude ? 'extension-checkboxes-include' : 'extension-checkboxes-exclude';
    const container = document.getElementById(containerId);
    const selectedList = isInclude ? state.includeExtensions : state.excludeExtensions;
    
    if (state.extensions.length === 0) {
        container.innerHTML = '<p class="text-sm text-slate-500">No extensions found</p>';
        return;
    }
    
    // Filter extensions based on search term
    let filteredExtensions = state.extensions;
    if (searchTerm) {
        const term = searchTerm.toLowerCase().replace(/^\./, '');
        filteredExtensions = state.extensions.filter(ext => 
            ext.extension.toLowerCase().includes(term)
        );
    }
    
    if (filteredExtensions.length === 0) {
        container.innerHTML = `<p class="text-sm text-slate-500">No matching extensions</p>`;
        return;
    }
    
    // Show filtered or top 12 extensions
    const displayExtensions = searchTerm ? filteredExtensions : filteredExtensions.slice(0, 12);
    const checkboxClass = isInclude 
        ? 'text-primary-500 border-slate-300' 
        : 'text-red-500 border-red-300';
    
    container.innerHTML = displayExtensions.map(ext => `
        <label class="flex items-center cursor-pointer hover:bg-slate-100 dark:hover:bg-slate-600 px-2 py-0.5 rounded text-xs">
            <input type="checkbox" value="${ext.extension}" 
                onchange="toggleExtension('${ext.extension}', '${state.activeExtensionTab}')"
                ${selectedList.includes(ext.extension) ? 'checked' : ''}
                class="w-3.5 h-3.5 ${checkboxClass} rounded focus:ring-primary-500">
            <span class="ml-2 text-slate-700 dark:text-slate-300">${ext.extension}</span>
            <span class="ml-auto text-slate-400">${formatNumber(ext.count)}</span>
        </label>
    `).join('');
    
    // Show "Show all" only when not searching and there are more
    if (!searchTerm && state.extensions.length > 12) {
        container.innerHTML += `
            <button onclick="showAllExtensions()" class="w-full text-xs text-primary-500 hover:text-primary-600 py-1">
                Show all (${state.extensions.length})
            </button>
        `;
    }
    
    // Update chips
    renderExtensionChips();
}

// Switch between Include/Exclude tabs
function switchExtensionTab(tab) {
    state.activeExtensionTab = tab;
    
    // Update tab buttons
    const includeTab = document.getElementById('tab-include');
    const excludeTab = document.getElementById('tab-exclude');
    const includeList = document.getElementById('extension-checkboxes-include');
    const excludeList = document.getElementById('extension-checkboxes-exclude');
    const includeChips = document.getElementById('include-chips');
    const excludeChips = document.getElementById('exclude-chips');
    
    if (tab === 'include') {
        includeTab.className = 'flex-1 px-3 py-1.5 text-xs font-medium rounded-md transition-colors bg-white dark:bg-slate-600 text-primary-600 dark:text-primary-300 shadow-sm';
        excludeTab.className = 'flex-1 px-3 py-1.5 text-xs font-medium rounded-md transition-colors text-slate-600 dark:text-slate-400';
        includeList.classList.remove('hidden');
        excludeList.classList.add('hidden');
        includeChips.classList.remove('hidden');
        excludeChips.classList.add('hidden');
    } else {
        excludeTab.className = 'flex-1 px-3 py-1.5 text-xs font-medium rounded-md transition-colors bg-white dark:bg-slate-600 text-red-600 dark:text-red-300 shadow-sm';
        includeTab.className = 'flex-1 px-3 py-1.5 text-xs font-medium rounded-md transition-colors text-slate-600 dark:text-slate-400';
        excludeList.classList.remove('hidden');
        includeList.classList.add('hidden');
        excludeChips.classList.remove('hidden');
        includeChips.classList.add('hidden');
    }
    
    // Re-render the extension list for the new tab
    renderExtensionFilters(state.extensionSearchTerm);
}

// Render extension chips
function renderExtensionChips() {
    const includeChipsContainer = document.getElementById('include-chips');
    const excludeChipsContainer = document.getElementById('exclude-chips');
    
    // Include chips
    if (state.includeExtensions.length > 0) {
        includeChipsContainer.innerHTML = state.includeExtensions.map(ext => `
            <span class="ext-chip">
                ${ext}
                <button onclick="removeExtension('${ext}', 'include')" title="Remove">
                    <svg class="w-2.5 h-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </span>
        `).join('');
    } else {
        includeChipsContainer.innerHTML = '<span class="text-xs text-slate-400">No extensions selected</span>';
    }
    
    // Exclude chips
    if (state.excludeExtensions.length > 0) {
        excludeChipsContainer.innerHTML = state.excludeExtensions.map(ext => `
            <span class="ext-chip exclude">
                ${ext}
                <button onclick="removeExtension('${ext}', 'exclude')" title="Remove">
                    <svg class="w-2.5 h-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </span>
        `).join('');
    } else {
        excludeChipsContainer.innerHTML = '<span class="text-xs text-slate-400">No extensions to exclude</span>';
    }
}

// Filter extensions by search term
function filterExtensions(searchTerm) {
    state.extensionSearchTerm = searchTerm;
    renderExtensionFilters(searchTerm);
}

// Toggle extension selection
function toggleExtension(ext, mode) {
    const list = mode === 'include' ? state.includeExtensions : state.excludeExtensions;
    const index = list.indexOf(ext);
    
    if (index > -1) {
        list.splice(index, 1);
    } else {
        list.push(ext);
    }
    
    renderExtensionChips();
}

// Remove extension from chips
function removeExtension(ext, mode) {
    const list = mode === 'include' ? state.includeExtensions : state.excludeExtensions;
    const index = list.indexOf(ext);
    
    if (index > -1) {
        list.splice(index, 1);
        renderExtensionFilters(state.extensionSearchTerm);
    }
}

function showAllExtensions() {
    const isInclude = state.activeExtensionTab === 'include';
    const containerId = isInclude ? 'extension-checkboxes-include' : 'extension-checkboxes-exclude';
    const container = document.getElementById(containerId);
    const selectedList = isInclude ? state.includeExtensions : state.excludeExtensions;
    const searchTerm = state.extensionSearchTerm;
    
    // Filter if search term exists
    let extensionsToShow = state.extensions;
    if (searchTerm) {
        const term = searchTerm.toLowerCase().replace(/^\./, '');
        extensionsToShow = state.extensions.filter(ext => 
            ext.extension.toLowerCase().includes(term)
        );
    }
    
    const checkboxClass = isInclude 
        ? 'text-primary-500 border-slate-300' 
        : 'text-red-500 border-red-300';
    
    container.innerHTML = extensionsToShow.map(ext => `
        <label class="flex items-center cursor-pointer hover:bg-slate-100 dark:hover:bg-slate-600 px-2 py-0.5 rounded text-xs">
            <input type="checkbox" value="${ext.extension}" 
                onchange="toggleExtension('${ext.extension}', '${state.activeExtensionTab}')"
                ${selectedList.includes(ext.extension) ? 'checked' : ''}
                class="w-3.5 h-3.5 ${checkboxClass} rounded focus:ring-primary-500">
            <span class="ml-2 text-slate-700 dark:text-slate-300">${ext.extension}</span>
            <span class="ml-auto text-slate-400">${formatNumber(ext.count)}</span>
        </label>
    `).join('');
}

// ============== Load Stats ==============
async function loadStats() {
    const data = await fetchAPI('/api/stats');
    
    if (data && data.success) {
        document.getElementById('total-domains').textContent = formatNumber(data.data.total_domains);
        document.getElementById('stats-badge').classList.remove('hidden');
    }
}

// ============== Load Domains ==============
async function loadDomains() {
    showLoading(true);
    
    const params = buildSearchParams();
    const data = await fetchAPI(`/api/domains?${params}`);
    
    showLoading(false);
    
    if (data && data.success) {
        state.totalDomains = data.data.total;
        state.totalPages = data.data.total_pages;
        state.currentPage = data.data.page;
        
        renderDomains(data.data.domains);
        renderPagination();
        updateResultsCount();
        renderActiveFilters();
    }
}

function buildSearchParams() {
    const params = new URLSearchParams();
    
    // Search
    const search = document.getElementById('search-input').value.trim();
    if (search) params.append('search', search);
    
    // Include Extensions
    if (state.includeExtensions.length > 0) {
        params.append('extensions', state.includeExtensions.join(','));
    }
    
    // Exclude Extensions
    if (state.excludeExtensions.length > 0) {
        params.append('exclude_extensions', state.excludeExtensions.join(','));
    }
    
    // Date range
    const dateFrom = document.getElementById('date-from').value;
    const dateTo = document.getElementById('date-to').value;
    if (dateFrom) params.append('date_from', dateFrom);
    if (dateTo) params.append('date_to', dateTo);
    
    // Length
    const minLength = document.getElementById('min-length').value;
    const maxLength = document.getElementById('max-length').value;
    if (minLength) params.append('min_length', minLength);
    if (maxLength) params.append('max_length', maxLength);
    
    // Toggles
    if (document.getElementById('no-numbers').checked) {
        params.append('has_numbers', 'false');
    }
    if (document.getElementById('no-hyphens').checked) {
        params.append('has_hyphens', 'false');
    }
    params.append('clean_only', document.getElementById('clean-only').checked);
    
    // Sort
    params.append('sort_by', document.getElementById('sort-by').value);
    params.append('sort_order', document.getElementById('sort-order').value);
    
    // Pagination
    params.append('page', state.currentPage);
    params.append('per_page', state.perPage);
    
    return params.toString();
}

function renderDomains(domains) {
    const tbody = document.getElementById('domains-table');
    
    // Store current domains for selection reference
    state.currentDomains = domains;
    
    if (domains.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="6" class="px-5 py-12 text-center">
                    <div class="flex flex-col items-center">
                        <svg class="w-12 h-12 text-slate-300 dark:text-slate-600 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path>
                        </svg>
                        <p class="text-slate-500 dark:text-slate-400">No domains found</p>
                        <p class="text-sm text-slate-400 dark:text-slate-500">Try adjusting your filters</p>
                    </div>
                </td>
            </tr>
        `;
        // Reset select all checkbox
        document.getElementById('select-all').checked = false;
        return;
    }
    
    tbody.innerHTML = domains.map((domain, index) => {
        const fullDomain = domain.domain_name + domain.extension;
        const isSelected = state.selectedDomains.some(d => 
            d.domain_name + d.extension === fullDomain
        );
        
        return `
        <tr class="domain-row transition-colors ${isSelected ? 'bg-primary-50 dark:bg-primary-900/20' : ''}">
            <td class="px-3 py-3">
                <input type="checkbox" data-index="${index}" 
                    ${isSelected ? 'checked' : ''}
                    onchange="toggleDomainSelection(${index})"
                    class="domain-checkbox w-4 h-4 text-primary-500 border-slate-300 rounded focus:ring-primary-500 cursor-pointer">
            </td>
            <td class="px-3 py-3">
                <div class="flex items-center">
                    <span class="font-medium text-slate-800 dark:text-white">${escapeHtml(domain.domain_name)}</span>
                    <span class="text-slate-500 dark:text-slate-400">${escapeHtml(domain.extension)}</span>
                </div>
            </td>
            <td class="px-3 py-3">
                <span class="px-2 py-1 bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 text-xs font-medium rounded">
                    ${escapeHtml(domain.extension)}
                </span>
            </td>
            <td class="px-3 py-3 text-slate-600 dark:text-slate-400">${domain.length}</td>
            <td class="px-3 py-3 text-slate-600 dark:text-slate-400">${formatDate(domain.date_added)}</td>
            <td class="px-3 py-3">
                <div class="flex items-center space-x-1">
                    ${domain.has_numbers ? '<span class="px-1.5 py-0.5 bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-300 text-xs rounded">123</span>' : ''}
                    ${domain.has_hyphens ? '<span class="px-1.5 py-0.5 bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300 text-xs rounded">-</span>' : ''}
                </div>
            </td>
        </tr>
    `}).join('');
    
    // Update select all checkbox state
    updateSelectAllState();
}

function updateResultsCount() {
    const start = (state.currentPage - 1) * state.perPage + 1;
    const end = Math.min(state.currentPage * state.perPage, state.totalDomains);
    
    document.getElementById('results-count').textContent = `${formatNumber(state.totalDomains)} domains`;
    document.getElementById('pagination-info').textContent = 
        state.totalDomains > 0 
            ? `Showing ${formatNumber(start)} to ${formatNumber(end)} of ${formatNumber(state.totalDomains)} results`
            : 'No results';
}

// ============== Pagination ==============
function renderPagination() {
    const container = document.getElementById('pagination-buttons');
    
    if (state.totalPages <= 1) {
        container.innerHTML = '';
        return;
    }
    
    let buttons = [];
    
    // Previous button
    buttons.push(`
        <button onclick="goToPage(${state.currentPage - 1})" 
            ${state.currentPage === 1 ? 'disabled' : ''}
            class="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7"></path>
            </svg>
        </button>
    `);
    
    // Page numbers
    const maxVisible = 5;
    let startPage = Math.max(1, state.currentPage - Math.floor(maxVisible / 2));
    let endPage = Math.min(state.totalPages, startPage + maxVisible - 1);
    
    if (endPage - startPage < maxVisible - 1) {
        startPage = Math.max(1, endPage - maxVisible + 1);
    }
    
    if (startPage > 1) {
        buttons.push(`
            <button onclick="goToPage(1)" class="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors">1</button>
        `);
        if (startPage > 2) {
            buttons.push('<span class="px-2 text-slate-400">...</span>');
        }
    }
    
    for (let i = startPage; i <= endPage; i++) {
        const isActive = i === state.currentPage;
        buttons.push(`
            <button onclick="goToPage(${i})" 
                class="px-3 py-1.5 rounded-lg border transition-colors ${isActive 
                    ? 'bg-primary-500 border-primary-500 text-white' 
                    : 'border-slate-300 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700'}">${i}</button>
        `);
    }
    
    if (endPage < state.totalPages) {
        if (endPage < state.totalPages - 1) {
            buttons.push('<span class="px-2 text-slate-400">...</span>');
        }
        buttons.push(`
            <button onclick="goToPage(${state.totalPages})" class="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors">${state.totalPages}</button>
        `);
    }
    
    // Next button
    buttons.push(`
        <button onclick="goToPage(${state.currentPage + 1})" 
            ${state.currentPage === state.totalPages ? 'disabled' : ''}
            class="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path>
            </svg>
        </button>
    `);
    
    container.innerHTML = buttons.join('');
}

function goToPage(page) {
    if (page < 1 || page > state.totalPages) return;
    state.currentPage = page;
    loadDomains();
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

// Change per page results
function changePerPage() {
    const perPageSelect = document.getElementById('per-page');
    state.perPage = parseInt(perPageSelect.value);
    state.currentPage = 1; // Reset to first page
    loadDomains();
}

// ============== Filters ==============
function applyFilters() {
    state.currentPage = 1;
    
    // Sync include extensions from checkboxes if on include tab
    if (state.activeExtensionTab === 'include') {
        state.includeExtensions = [];
        document.querySelectorAll('#extension-checkboxes-include input[type="checkbox"]:checked').forEach(cb => {
            state.includeExtensions.push(cb.value);
        });
    }
    
    // Sync exclude extensions from checkboxes if on exclude tab
    if (state.activeExtensionTab === 'exclude') {
        state.excludeExtensions = [];
        document.querySelectorAll('#extension-checkboxes-exclude input[type="checkbox"]:checked').forEach(cb => {
            state.excludeExtensions.push(cb.value);
        });
    }
    
    renderExtensionChips();
    renderActiveFilters();
    loadDomains();
}

function resetFilters() {
    document.getElementById('search-input').value = '';
    document.getElementById('date-from').value = '';
    document.getElementById('date-to').value = '';
    document.getElementById('min-length').value = '';
    document.getElementById('max-length').value = '';
    document.getElementById('no-numbers').checked = false;
    document.getElementById('no-hyphens').checked = false;
    document.getElementById('clean-only').checked = true;
    document.getElementById('sort-by').value = 'date_added';
    document.getElementById('sort-order').value = 'desc';
    
    // Clear extension search
    document.getElementById('extension-search').value = '';
    state.extensionSearchTerm = '';
    
    // Clear both include and exclude lists
    state.includeExtensions = [];
    state.excludeExtensions = [];
    state.activeExtensionTab = 'include';
    state.currentPage = 1;
    
    // Reset to include tab
    switchExtensionTab('include');
    
    // Re-render extension filters
    renderExtensionFilters();
    renderActiveFilters();
    
    loadDomains();
}

// ============== Active Filters Display ==============
function renderActiveFilters() {
    const bar = document.getElementById('active-filters-bar');
    const list = document.getElementById('active-filters-list');
    
    const filters = [];
    
    // Search
    const search = document.getElementById('search-input').value.trim();
    if (search) {
        filters.push({ type: 'search', label: `Search: "${search}"`, value: search });
    }
    
    // Include Extensions
    state.includeExtensions.forEach(ext => {
        filters.push({ type: 'include', label: ext, value: ext });
    });
    
    // Exclude Extensions
    state.excludeExtensions.forEach(ext => {
        filters.push({ type: 'exclude', label: ext, value: ext, isExclude: true });
    });
    
    // Date Range
    const dateFrom = document.getElementById('date-from').value;
    const dateTo = document.getElementById('date-to').value;
    if (dateFrom || dateTo) {
        const dateLabel = dateFrom && dateTo 
            ? `Date: ${dateFrom} to ${dateTo}`
            : dateFrom ? `From: ${dateFrom}` : `To: ${dateTo}`;
        filters.push({ type: 'date', label: dateLabel });
    }
    
    // Length
    const minLength = document.getElementById('min-length').value;
    const maxLength = document.getElementById('max-length').value;
    if (minLength || maxLength) {
        const lengthLabel = minLength && maxLength 
            ? `Length: ${minLength}-${maxLength}`
            : minLength ? `Min Length: ${minLength}` : `Max Length: ${maxLength}`;
        filters.push({ type: 'length', label: lengthLabel });
    }
    
    // Toggles
    if (document.getElementById('no-numbers').checked) {
        filters.push({ type: 'no-numbers', label: 'No Numbers' });
    }
    if (document.getElementById('no-hyphens').checked) {
        filters.push({ type: 'no-hyphens', label: 'No Hyphens' });
    }
    
    // Show/hide bar based on filters
    if (filters.length > 0) {
        bar.classList.remove('hidden');
        list.innerHTML = filters.map(f => `
            <span class="filter-tag ${f.isExclude ? 'exclude' : ''}">
                ${f.isExclude ? '✕ ' : ''}${escapeHtml(f.label)}
                <button onclick="removeActiveFilter('${f.type}', '${f.value || ''}')" title="Remove filter">
                    <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </span>
        `).join('');
    } else {
        bar.classList.add('hidden');
    }
}

// Remove individual active filter
function removeActiveFilter(type, value) {
    switch(type) {
        case 'search':
            document.getElementById('search-input').value = '';
            break;
        case 'include':
            const includeIdx = state.includeExtensions.indexOf(value);
            if (includeIdx > -1) state.includeExtensions.splice(includeIdx, 1);
            break;
        case 'exclude':
            const excludeIdx = state.excludeExtensions.indexOf(value);
            if (excludeIdx > -1) state.excludeExtensions.splice(excludeIdx, 1);
            break;
        case 'date':
            document.getElementById('date-from').value = '';
            document.getElementById('date-to').value = '';
            break;
        case 'length':
            document.getElementById('min-length').value = '';
            document.getElementById('max-length').value = '';
            break;
        case 'no-numbers':
            document.getElementById('no-numbers').checked = false;
            break;
        case 'no-hyphens':
            document.getElementById('no-hyphens').checked = false;
            break;
    }
    
    renderExtensionFilters(state.extensionSearchTerm);
    renderActiveFilters();
    state.currentPage = 1;
    loadDomains();
}

// ============== Import Modal ==============
function openImportModal() {
    document.getElementById('import-modal').classList.remove('hidden');
    document.getElementById('import-modal').classList.add('flex');
    resetImportModal();
}

function closeImportModal() {
    document.getElementById('import-modal').classList.add('hidden');
    document.getElementById('import-modal').classList.remove('flex');
}

function resetImportModal() {
    state.filesToImport = [];
    document.getElementById('file-input').value = '';
    document.getElementById('file-queue').classList.add('hidden');
    document.getElementById('import-progress').classList.add('hidden');
    document.getElementById('import-results').classList.add('hidden');
    document.getElementById('import-btn').disabled = true;
    document.getElementById('use-manual-date').checked = false;
    document.getElementById('manual-date').disabled = true;
    document.getElementById('manual-date').value = '';
}

function handleFiles(files) {
    for (const file of files) {
        if (file.name.toLowerCase().endsWith('.csv')) {
            // Check for duplicates
            if (!state.filesToImport.find(f => f.name === file.name)) {
                state.filesToImport.push(file);
            }
        }
    }
    
    if (state.filesToImport.length > 0) {
        renderFileQueue();
        document.getElementById('file-queue').classList.remove('hidden');
        document.getElementById('import-btn').disabled = false;
    }
}

async function renderFileQueue() {
    const container = document.getElementById('file-list');
    
    const items = await Promise.all(state.filesToImport.map(async (file, index) => {
        // Try to detect date from filename
        const dateData = await fetchAPI(`/api/import/parse-date?filename=${encodeURIComponent(file.name)}`);
        const detected = dateData?.data?.detected;
        const date = dateData?.data?.date;
        
        return `
            <div class="flex items-center justify-between p-2 bg-slate-50 dark:bg-slate-700/50 rounded-lg">
                <div class="flex items-center space-x-2 min-w-0">
                    <svg class="w-5 h-5 text-slate-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
                    </svg>
                    <span class="text-sm text-slate-700 dark:text-slate-300 truncate">${escapeHtml(file.name)}</span>
                </div>
                <div class="flex items-center space-x-2 flex-shrink-0">
                    ${detected 
                        ? `<span class="text-xs text-green-600 dark:text-green-400">${date}</span>`
                        : `<span class="text-xs text-yellow-600 dark:text-yellow-400">Date needed</span>`
                    }
                    <button onclick="removeFile(${index})" class="p-1 hover:bg-slate-200 dark:hover:bg-slate-600 rounded transition-colors">
                        <svg class="w-4 h-4 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                        </svg>
                    </button>
                </div>
            </div>
        `;
    }));
    
    container.innerHTML = items.join('');
}

function removeFile(index) {
    state.filesToImport.splice(index, 1);
    
    if (state.filesToImport.length === 0) {
        document.getElementById('file-queue').classList.add('hidden');
        document.getElementById('import-btn').disabled = true;
    } else {
        renderFileQueue();
    }
}

async function startImport() {
    if (state.filesToImport.length === 0) return;
    
    document.getElementById('import-btn').disabled = true;
    document.getElementById('import-progress').classList.remove('hidden');
    document.getElementById('import-results').classList.add('hidden');
    
    const results = [];
    const totalFiles = state.filesToImport.length;
    
    // Get manual date if set
    const useManualDate = document.getElementById('use-manual-date').checked;
    const manualDate = document.getElementById('manual-date').value;
    
    for (let i = 0; i < totalFiles; i++) {
        const file = state.filesToImport[i];
        
        // Update progress
        const percent = Math.round(((i) / totalFiles) * 100);
        document.getElementById('progress-text').textContent = `Importing ${file.name}...`;
        document.getElementById('progress-percent').textContent = `${percent}%`;
        document.getElementById('progress-bar').style.width = `${percent}%`;
        
        try {
            const formData = new FormData();
            formData.append('file', file);
            if (useManualDate && manualDate) {
                formData.append('import_date', manualDate);
            }
            
            const response = await fetch('/api/import', {
                method: 'POST',
                body: formData
            });
            
            const data = await response.json();
            results.push(data.success ? data.data : { filename: file.name, status: 'error', error_message: data.error });
        } catch (error) {
            results.push({ filename: file.name, status: 'error', error_message: error.message });
        }
    }
    
    // Complete
    document.getElementById('progress-text').textContent = 'Import complete!';
    document.getElementById('progress-percent').textContent = '100%';
    document.getElementById('progress-bar').style.width = '100%';
    
    // Show results
    showImportResults(results);
    
    // Reload data
    loadExtensions();
    loadStats();
    loadDomains();
}

function showImportResults(results) {
    document.getElementById('import-results').classList.remove('hidden');
    
    const container = document.getElementById('results-list');
    container.innerHTML = results.map(r => `
        <div class="p-3 rounded-lg ${r.status === 'success' ? 'bg-green-50 dark:bg-green-900/20' : 'bg-red-50 dark:bg-red-900/20'}">
            <div class="flex items-center justify-between">
                <span class="font-medium text-sm ${r.status === 'success' ? 'text-green-700 dark:text-green-300' : 'text-red-700 dark:text-red-300'}">
                    ${escapeHtml(r.filename)}
                </span>
                ${r.status === 'success' 
                    ? `<span class="text-xs text-green-600 dark:text-green-400">${formatNumber(r.imported)} imported</span>`
                    : `<span class="text-xs text-red-600 dark:text-red-400">Failed</span>`
                }
            </div>
            ${r.status === 'success' ? `
                <div class="mt-1 text-xs text-slate-500 dark:text-slate-400">
                    Date: ${r.date} | Duplicates: ${formatNumber(r.duplicates)} | Blocked: ${formatNumber(r.blocked_adult + r.blocked_special + r.blocked_invalid)}
                </div>
            ` : `
                <div class="mt-1 text-xs text-red-500">${escapeHtml(r.error_message || 'Unknown error')}</div>
            `}
        </div>
    `).join('');
    
    // Clear file queue
    state.filesToImport = [];
}

// ============== Export ==============
function exportCSV() {
    const params = buildSearchParams();
    const maxRows = 10000;
    
    // Show confirmation
    if (state.totalDomains > maxRows) {
        if (!confirm(`Exporting ${formatNumber(maxRows)} of ${formatNumber(state.totalDomains)} domains. Continue?`)) {
            return;
        }
    }
    
    // Trigger download
    window.location.href = `/api/export?${params}&max_rows=${maxRows}`;
    showToast('Export started...', 'success');
}

// ============== Utilities ==============
function showLoading(show) {
    state.isLoading = show;
    const overlay = document.getElementById('loading-overlay');
    if (show) {
        overlay.classList.remove('hidden');
        overlay.classList.add('flex');
    } else {
        overlay.classList.add('hidden');
        overlay.classList.remove('flex');
    }
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    
    const colors = {
        success: 'bg-green-500',
        error: 'bg-red-500',
        info: 'bg-blue-500',
        warning: 'bg-yellow-500'
    };
    
    const toast = document.createElement('div');
    toast.className = `${colors[type]} text-white px-4 py-3 rounded-lg shadow-lg transform transition-all duration-300 translate-x-full`;
    toast.innerHTML = `
        <div class="flex items-center space-x-2">
            <span>${escapeHtml(message)}</span>
            <button onclick="this.parentElement.parentElement.remove()" class="ml-2 hover:opacity-80">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                </svg>
            </button>
        </div>
    `;
    
    container.appendChild(toast);
    
    // Animate in
    setTimeout(() => toast.classList.remove('translate-x-full'), 10);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        toast.classList.add('translate-x-full');
        setTimeout(() => toast.remove(), 300);
    }, 5000);
}

function formatNumber(num) {
    return new Intl.NumberFormat('en-IN').format(num);
}

function formatDate(dateStr) {
    if (!dateStr) return '-';
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ============== Domain Selection ==============
function toggleDomainSelection(index) {
    const domain = state.currentDomains[index];
    if (!domain) return;
    
    const fullDomain = domain.domain_name + domain.extension;
    const existingIndex = state.selectedDomains.findIndex(d => 
        d.domain_name + d.extension === fullDomain
    );
    
    if (existingIndex > -1) {
        // Remove from selection
        state.selectedDomains.splice(existingIndex, 1);
    } else {
        // Add to selection
        state.selectedDomains.push({...domain});
    }
    
    updateSelectionBar();
    updateSelectAllState();
    
    // Update row highlight
    const row = document.querySelector(`input[data-index="${index}"]`)?.closest('tr');
    if (row) {
        if (existingIndex > -1) {
            row.classList.remove('bg-primary-50', 'dark:bg-primary-900/20');
        } else {
            row.classList.add('bg-primary-50', 'dark:bg-primary-900/20');
        }
    }
}

function toggleSelectAll() {
    const selectAllCheckbox = document.getElementById('select-all');
    const isChecked = selectAllCheckbox.checked;
    
    if (isChecked) {
        // Add all current page domains to selection (avoiding duplicates)
        state.currentDomains.forEach(domain => {
            const fullDomain = domain.domain_name + domain.extension;
            const exists = state.selectedDomains.some(d => 
                d.domain_name + d.extension === fullDomain
            );
            if (!exists) {
                state.selectedDomains.push({...domain});
            }
        });
    } else {
        // Remove only current page domains from selection
        state.currentDomains.forEach(domain => {
            const fullDomain = domain.domain_name + domain.extension;
            const index = state.selectedDomains.findIndex(d => 
                d.domain_name + d.extension === fullDomain
            );
            if (index > -1) {
                state.selectedDomains.splice(index, 1);
            }
        });
    }
    
    // Update UI
    document.querySelectorAll('.domain-checkbox').forEach((cb, index) => {
        cb.checked = isChecked;
        const row = cb.closest('tr');
        if (isChecked) {
            row.classList.add('bg-primary-50', 'dark:bg-primary-900/20');
        } else {
            row.classList.remove('bg-primary-50', 'dark:bg-primary-900/20');
        }
    });
    
    updateSelectionBar();
}

function updateSelectAllState() {
    const selectAllCheckbox = document.getElementById('select-all');
    const checkboxes = document.querySelectorAll('.domain-checkbox');
    
    if (checkboxes.length === 0) {
        selectAllCheckbox.checked = false;
        selectAllCheckbox.indeterminate = false;
        return;
    }
    
    const checkedCount = document.querySelectorAll('.domain-checkbox:checked').length;
    
    if (checkedCount === 0) {
        selectAllCheckbox.checked = false;
        selectAllCheckbox.indeterminate = false;
    } else if (checkedCount === checkboxes.length) {
        selectAllCheckbox.checked = true;
        selectAllCheckbox.indeterminate = false;
    } else {
        selectAllCheckbox.checked = false;
        selectAllCheckbox.indeterminate = true;
    }
}

function updateSelectionBar() {
    const selectionBar = document.getElementById('selection-bar');
    const selectedCount = document.getElementById('selected-count');
    
    if (state.selectedDomains.length > 0) {
        selectionBar.classList.remove('hidden');
        selectedCount.textContent = `${formatNumber(state.selectedDomains.length)} selected`;
    } else {
        selectionBar.classList.add('hidden');
    }
}

function clearSelection() {
    state.selectedDomains = [];
    
    // Uncheck all checkboxes
    document.getElementById('select-all').checked = false;
    document.getElementById('select-all').indeterminate = false;
    document.querySelectorAll('.domain-checkbox').forEach(cb => {
        cb.checked = false;
        cb.closest('tr').classList.remove('bg-primary-50', 'dark:bg-primary-900/20');
    });
    
    updateSelectionBar();
}

async function copyDomains(format) {
    if (state.selectedDomains.length === 0) {
        showToast('No domains selected', 'warning');
        return;
    }
    
    let textToCopy = '';
    
    if (format === 'domains') {
        // Just domain names with extensions
        textToCopy = state.selectedDomains
            .map(d => d.domain_name + d.extension)
            .join('\n');
    } else if (format === 'csv') {
        // CSV format with header
        const headers = ['Domain', 'Extension', 'Length', 'Date', 'Has Numbers', 'Has Hyphens'];
        const rows = state.selectedDomains.map(d => [
            d.domain_name + d.extension,
            d.extension,
            d.length,
            d.date_added || '',
            d.has_numbers ? 'Yes' : 'No',
            d.has_hyphens ? 'Yes' : 'No'
        ]);
        
        textToCopy = [headers.join(','), ...rows.map(r => r.join(','))].join('\n');
    }
    
    try {
        await navigator.clipboard.writeText(textToCopy);
        showToast(`${formatNumber(state.selectedDomains.length)} domains copied to clipboard!`, 'success');
    } catch (err) {
        // Fallback for older browsers
        const textarea = document.createElement('textarea');
        textarea.value = textToCopy;
        textarea.style.position = 'fixed';
        textarea.style.opacity = '0';
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
        showToast(`${formatNumber(state.selectedDomains.length)} domains copied to clipboard!`, 'success');
    }
}
