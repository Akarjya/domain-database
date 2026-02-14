/**
 * Domain Checker - Frontend JavaScript
 * Handles domain checking workflow, progress tracking, and results display
 */

// ============== State ==============
const state = {
    currentJobId: null,
    pollInterval: null,
    currentResultType: 'homepage_indexed',
    currentResults: []
};

// ============== Initialization ==============
document.addEventListener('DOMContentLoaded', () => {
    initializeDarkMode();
    setupEventListeners();
});

function setupEventListeners() {
    const textarea = document.getElementById('domains-input');
    textarea.addEventListener('input', updateDomainCount);
    
    // Allow Enter key in textarea (don't submit)
    textarea.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && e.ctrlKey) {
            e.preventDefault();
            startChecking();
        }
    });
}

// ============== Dark Mode ==============
function initializeDarkMode() {
    const isDark = localStorage.getItem('darkMode') === 'true' || 
        (!localStorage.getItem('darkMode') && window.matchMedia('(prefers-color-scheme: dark)').matches);
    if (isDark) document.documentElement.classList.add('dark');
}

function toggleDarkMode() {
    const isDark = document.documentElement.classList.toggle('dark');
    localStorage.setItem('darkMode', isDark);
}

// ============== Input Handling ==============
function updateDomainCount() {
    const textarea = document.getElementById('domains-input');
    const lines = textarea.value.split('\n');
    const domains = lines.filter(d => d.trim() && d.trim().includes('.'));
    const count = domains.length;
    
    document.getElementById('domain-count').textContent = `${count} domain${count !== 1 ? 's' : ''}`;
    document.getElementById('estimated-cost').textContent = ((count / 1000) * 1).toFixed(2);
    document.getElementById('start-btn').disabled = count === 0;
}

function clearInput() {
    document.getElementById('domains-input').value = '';
    updateDomainCount();
}

// ============== Start Checking ==============
async function startChecking() {
    const textarea = document.getElementById('domains-input');
    const lines = textarea.value.split('\n');
    const domains = lines.filter(d => d.trim() && d.trim().includes('.'));
    
    if (domains.length === 0) {
        showToast('Please enter some domains', 'warning');
        return;
    }
    
    // Disable input
    document.getElementById('start-btn').disabled = true;
    document.getElementById('domains-input').disabled = true;
    
    try {
        const response = await fetch('/api/checker/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ domains })
        });
        
        const data = await response.json();
        
        if (data.success) {
            state.currentJobId = data.data.job_id;
            showProgressSection();
            startPolling();
            showToast(`Processing ${data.data.total_domains} domains...`, 'success');
        } else {
            showToast(data.error || data.detail || 'Failed to start', 'error');
            resetInput();
        }
    } catch (error) {
        console.error('Start error:', error);
        showToast('Error: ' + error.message, 'error');
        resetInput();
    }
}

function resetInput() {
    document.getElementById('start-btn').disabled = false;
    document.getElementById('domains-input').disabled = false;
    updateDomainCount();
}

// ============== Progress Tracking ==============
function showProgressSection() {
    document.getElementById('input-section').classList.add('opacity-50', 'pointer-events-none');
    document.getElementById('progress-section').classList.remove('hidden');
    document.getElementById('results-section').classList.add('hidden');
    document.getElementById('new-check-section').classList.add('hidden');
}

function startPolling() {
    // Poll every 1.5 seconds
    state.pollInterval = setInterval(pollStatus, 1500);
    pollStatus(); // Immediate first poll
}

async function pollStatus() {
    if (!state.currentJobId) return;
    
    try {
        const response = await fetch(`/api/checker/status/${state.currentJobId}`);
        const data = await response.json();
        
        if (data.success) {
            updateProgress(data.data);
            
            if (data.data.status === 'completed') {
                stopPolling();
                onJobCompleted();
            } else if (data.data.status === 'error') {
                stopPolling();
                showToast('Job failed. Please try again.', 'error');
                resetInput();
                document.getElementById('input-section').classList.remove('opacity-50', 'pointer-events-none');
                document.getElementById('progress-section').classList.add('hidden');
            }
        }
    } catch (error) {
        console.error('Polling error:', error);
    }
}

function stopPolling() {
    if (state.pollInterval) {
        clearInterval(state.pollInterval);
        state.pollInterval = null;
    }
}

function updateProgress(status) {
    const step1 = status.progress.step1;
    const step2 = status.progress.step2;
    
    // Step 1 progress
    document.getElementById('step1-progress-bar').style.width = `${step1.percentage}%`;
    document.getElementById('step1-progress-text').textContent = `${step1.completed}/${step1.total} (${step1.percentage}%)`;
    
    // Step 2 progress
    if (step2.total > 0) {
        document.getElementById('step2-progress-bar').style.width = `${step2.percentage}%`;
        document.getElementById('step2-progress-text').textContent = `${step2.completed}/${step2.total} (${step2.percentage}%)`;
    } else if (step1.percentage >= 100) {
        document.getElementById('step2-progress-text').textContent = 'N/A (Namecheap not configured)';
    }
    
    // Stats
    document.getElementById('stat-indexed').textContent = status.stats.indexed;
    document.getElementById('stat-homepage').textContent = status.stats.homepage_indexed;
    document.getElementById('stat-available').textContent = status.stats.available;
}

// ============== Results ==============
async function onJobCompleted() {
    // Hide spinner, update text
    document.getElementById('progress-spinner').style.display = 'none';
    document.querySelector('#progress-section h3').innerHTML = '✅ Processing Completed!';
    
    showToast('Processing completed!', 'success');
    
    // Load results
    await loadResults('homepage_indexed');
    
    // Show results section
    document.getElementById('results-section').classList.remove('hidden');
    document.getElementById('new-check-section').classList.remove('hidden');
    
    // Update counts
    await updateResultCounts();
}

async function loadResults(resultType) {
    state.currentResultType = resultType;
    
    try {
        const response = await fetch(`/api/checker/results/${state.currentJobId}?result_type=${resultType}`);
        const data = await response.json();
        
        if (data.success) {
            state.currentResults = data.data.results;
            renderResults(data.data.results);
        }
    } catch (error) {
        console.error('Error loading results:', error);
        showToast('Error loading results', 'error');
    }
}

async function updateResultCounts() {
    try {
        // Get homepage_indexed count
        const homepageResp = await fetch(`/api/checker/results/${state.currentJobId}?result_type=homepage_indexed`);
        const homepageData = await homepageResp.json();
        document.getElementById('count-homepage').textContent = homepageData.data?.count || 0;
        
        // Get no_homepage count
        const noHomeResp = await fetch(`/api/checker/results/${state.currentJobId}?result_type=no_homepage`);
        const noHomeData = await noHomeResp.json();
        document.getElementById('count-no-homepage').textContent = noHomeData.data?.count || 0;
    } catch (error) {
        console.error('Error updating counts:', error);
    }
}

function renderResults(results) {
    const tbody = document.getElementById('results-table');
    const noResults = document.getElementById('no-results');
    
    if (results.length === 0) {
        tbody.innerHTML = '';
        noResults.classList.remove('hidden');
        return;
    }
    
    noResults.classList.add('hidden');
    
    tbody.innerHTML = results.map(r => `
        <tr class="hover:bg-slate-50 dark:hover:bg-slate-700/50 transition-colors">
            <td class="px-4 py-3">
                <span class="font-medium text-slate-800 dark:text-white">${escapeHtml(r.domain)}</span>
            </td>
            <td class="px-4 py-3">
                <span class="px-2 py-1 bg-primary-100 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300 text-sm font-medium rounded">
                    ${r.indexed_pages}
                </span>
            </td>
            <td class="px-4 py-3">
                ${r.homepage_indexed 
                    ? '<span class="px-2 py-1 bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 text-xs font-medium rounded">✓ Yes</span>'
                    : '<span class="px-2 py-1 bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-300 text-xs font-medium rounded">No</span>'
                }
            </td>
            <td class="px-4 py-3">
                ${r.is_available === true
                    ? '<span class="px-2 py-1 bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 text-xs font-medium rounded">✓ Available</span>'
                    : r.is_available === false
                        ? '<span class="px-2 py-1 bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300 text-xs font-medium rounded">Taken</span>'
                        : '<span class="text-slate-400 text-xs">N/A</span>'
                }
            </td>
            <td class="px-4 py-3">
                ${r.is_premium 
                    ? '<span class="px-2 py-1 bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300 text-xs font-medium rounded">Premium</span>'
                    : '<span class="text-slate-400">-</span>'
                }
            </td>
        </tr>
    `).join('');
}

function switchResultTab(resultType) {
    state.currentResultType = resultType;
    
    // Update tab styles
    const tabHomepage = document.getElementById('tab-homepage');
    const tabNoHomepage = document.getElementById('tab-no-homepage');
    
    if (resultType === 'homepage_indexed') {
        tabHomepage.className = 'px-3 py-1.5 text-sm font-medium rounded-md transition-colors bg-white dark:bg-slate-600 text-primary-600 dark:text-primary-300 shadow-sm';
        tabNoHomepage.className = 'px-3 py-1.5 text-sm font-medium rounded-md transition-colors text-slate-600 dark:text-slate-400';
    } else {
        tabNoHomepage.className = 'px-3 py-1.5 text-sm font-medium rounded-md transition-colors bg-white dark:bg-slate-600 text-yellow-600 dark:text-yellow-300 shadow-sm';
        tabHomepage.className = 'px-3 py-1.5 text-sm font-medium rounded-md transition-colors text-slate-600 dark:text-slate-400';
    }
    
    loadResults(resultType);
}

function exportResults() {
    if (!state.currentJobId) {
        showToast('No results to export', 'warning');
        return;
    }
    window.location.href = `/api/checker/export/${state.currentJobId}?result_type=${state.currentResultType}`;
    showToast('Export started', 'success');
}

async function copyDomains() {
    if (state.currentResults.length === 0) {
        showToast('No domains to copy', 'warning');
        return;
    }
    
    const domains = state.currentResults.map(r => r.domain).join('\n');
    
    try {
        await navigator.clipboard.writeText(domains);
        showToast(`${state.currentResults.length} domains copied!`, 'success');
    } catch (err) {
        // Fallback
        const textarea = document.createElement('textarea');
        textarea.value = domains;
        textarea.style.position = 'fixed';
        textarea.style.opacity = '0';
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
        showToast(`${state.currentResults.length} domains copied!`, 'success');
    }
}

// ============== Reset ==============
function resetChecker() {
    // Reset state
    state.currentJobId = null;
    state.currentResults = [];
    state.currentResultType = 'homepage_indexed';
    
    // Reset UI
    document.getElementById('domains-input').value = '';
    document.getElementById('domains-input').disabled = false;
    document.getElementById('start-btn').disabled = true;
    
    document.getElementById('input-section').classList.remove('opacity-50', 'pointer-events-none');
    document.getElementById('progress-section').classList.add('hidden');
    document.getElementById('results-section').classList.add('hidden');
    document.getElementById('new-check-section').classList.add('hidden');
    
    // Reset progress bars
    document.getElementById('step1-progress-bar').style.width = '0%';
    document.getElementById('step2-progress-bar').style.width = '0%';
    document.getElementById('step1-progress-text').textContent = '0/0';
    document.getElementById('step2-progress-text').textContent = 'Waiting...';
    
    // Reset stats
    document.getElementById('stat-indexed').textContent = '0';
    document.getElementById('stat-homepage').textContent = '0';
    document.getElementById('stat-available').textContent = '0';
    
    // Reset spinner
    document.getElementById('progress-spinner').style.display = 'inline-block';
    document.querySelector('#progress-section h3').innerHTML = '<span class="spinner mr-3" id="progress-spinner"></span>Processing...';
    
    updateDomainCount();
    
    // Scroll to top
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ============== Utilities ==============
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const colors = {
        success: 'bg-green-500',
        error: 'bg-red-500',
        info: 'bg-blue-500',
        warning: 'bg-yellow-500'
    };
    
    const toast = document.createElement('div');
    toast.className = `${colors[type]} text-white px-4 py-3 rounded-lg shadow-lg transform transition-all duration-300 flex items-center space-x-2`;
    toast.innerHTML = `
        <span>${escapeHtml(message)}</span>
        <button onclick="this.parentElement.remove()" class="ml-2 hover:opacity-80">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
            </svg>
        </button>
    `;
    
    container.appendChild(toast);
    
    // Auto remove after 4 seconds
    setTimeout(() => {
        toast.classList.add('opacity-0', 'translate-x-full');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
