/**
 * Domain Checker - Frontend JavaScript
 * Optimized for high-speed concurrent Google Index checking
 * Shows only homepage indexed domains with Wayback Machine links
 */

// ============== State ==============
const state = {
    currentJobId: null,
    pollInterval: null,
    currentResults: [],
    startTime: null
};

// ============== Initialization ==============
document.addEventListener('DOMContentLoaded', () => {
    initializeDarkMode();
    setupEventListeners();
});

function setupEventListeners() {
    const textarea = document.getElementById('domains-input');
    textarea.addEventListener('input', updateDomainCount);
    
    // Allow Ctrl+Enter to start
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
    const count = Math.min(domains.length, 500); // Max 500
    
    document.getElementById('domain-count').textContent = `${count} domain${count !== 1 ? 's' : ''}${domains.length > 500 ? ' (max 500)' : ''}`;
    
    // Estimated time: ~25 domains per second with concurrent requests
    const estimatedSeconds = Math.ceil(count / 25);
    document.getElementById('estimated-time').textContent = estimatedSeconds;
    
    // Cost: $1 per 1000 queries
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
            state.startTime = Date.now();
            showProgressSection();
            startPolling();
            showToast(`Processing ${data.data.total_domains} domains (25 concurrent)...`, 'success');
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
    // Poll every 1 second (faster polling for fast processing)
    state.pollInterval = setInterval(pollStatus, 1000);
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
    const progress = status.progress;
    
    // Update progress bar
    document.getElementById('progress-bar').style.width = `${progress.percentage}%`;
    document.getElementById('progress-text').textContent = `${progress.completed}/${progress.total} (${progress.percentage}%)`;
    
    // Stats
    document.getElementById('stat-indexed').textContent = status.stats.indexed;
    document.getElementById('stat-homepage').textContent = status.stats.homepage_indexed;
    
    // Update title with speed estimate
    if (progress.completed > 0 && state.startTime) {
        const elapsed = (Date.now() - state.startTime) / 1000;
        const speed = (progress.completed / elapsed).toFixed(1);
        document.getElementById('progress-title').textContent = `Processing... (${speed} domains/sec)`;
    }
}

// ============== Results ==============
async function onJobCompleted() {
    // Calculate final speed
    const elapsed = ((Date.now() - state.startTime) / 1000).toFixed(1);
    
    // Hide spinner, update text
    document.getElementById('progress-spinner').style.display = 'none';
    document.getElementById('progress-title').textContent = `✅ Completed in ${elapsed}s`;
    
    showToast(`Completed in ${elapsed} seconds!`, 'success');
    
    // Load results
    await loadResults();
    
    // Show results section
    document.getElementById('results-section').classList.remove('hidden');
    document.getElementById('new-check-section').classList.remove('hidden');
}

async function loadResults() {
    try {
        const response = await fetch(`/api/checker/results/${state.currentJobId}?result_type=homepage_indexed`);
        const data = await response.json();
        
        if (data.success) {
            state.currentResults = data.data.results;
            document.getElementById('result-count').textContent = data.data.count;
            renderResults(data.data.results);
        }
    } catch (error) {
        console.error('Error loading results:', error);
        showToast('Error loading results', 'error');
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
                <span class="px-2 py-1 bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 text-xs font-medium rounded">✓ Yes</span>
            </td>
            <td class="px-4 py-3 text-center">
                <button onclick="openWayback('${escapeHtml(r.domain)}')" 
                    class="px-3 py-1.5 bg-amber-100 dark:bg-amber-900/30 hover:bg-amber-200 dark:hover:bg-amber-900/50 text-amber-700 dark:text-amber-300 text-xs font-medium rounded-lg transition-colors inline-flex items-center">
                    <svg class="w-3.5 h-3.5 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"></path>
                    </svg>
                    Wayback
                </button>
            </td>
        </tr>
    `).join('');
}

function openWayback(domain) {
    const waybackUrl = `https://web.archive.org/web/*/${domain}`;
    window.open(waybackUrl, '_blank');
}

function exportResults() {
    if (!state.currentJobId) {
        showToast('No results to export', 'warning');
        return;
    }
    window.location.href = `/api/checker/export/${state.currentJobId}?result_type=homepage_indexed`;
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
    state.startTime = null;
    
    // Reset UI
    document.getElementById('domains-input').value = '';
    document.getElementById('domains-input').disabled = false;
    document.getElementById('start-btn').disabled = true;
    
    document.getElementById('input-section').classList.remove('opacity-50', 'pointer-events-none');
    document.getElementById('progress-section').classList.add('hidden');
    document.getElementById('results-section').classList.add('hidden');
    document.getElementById('new-check-section').classList.add('hidden');
    
    // Reset progress
    document.getElementById('progress-bar').style.width = '0%';
    document.getElementById('progress-text').textContent = '0/0 (0%)';
    document.getElementById('progress-title').textContent = 'Processing...';
    
    // Reset stats
    document.getElementById('stat-indexed').textContent = '0';
    document.getElementById('stat-homepage').textContent = '0';
    
    // Reset spinner
    document.getElementById('progress-spinner').style.display = 'inline-block';
    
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
