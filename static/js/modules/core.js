(() => {
  const originalFetch = window.fetch.bind(window);
  window.fetch = (input, init = {}) => {
    const method = (init.method || (input instanceof Request ? input.method : 'GET')).toUpperCase();
    if (!['GET', 'HEAD', 'OPTIONS', 'TRACE'].includes(method)) {
      const rawUrl = typeof input === 'string' ? input : input.url;
      const url = new URL(rawUrl, window.location.origin);
      if (url.origin === window.location.origin) {
        const token = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
        if (token) {
          const headers = new Headers(init.headers || (input instanceof Request ? input.headers : undefined));
          if (!headers.has('X-CSRFToken')) {
            headers.set('X-CSRFToken', token);
          }
          init = { ...init, headers };
        }
      }
    }
    return originalFetch(input, init);
  };
})();

// API Base URL
const API_BASE = '/api';

// Authenticated user state
let currentUser = null;
let authModalMode = 'login';

function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

async function loadAuthState() {
    try {
        const res = await fetch(`${API_BASE}/auth/me`);
        if (res.ok) {
            const data = await res.json();
            currentUser = data.authenticated ? data.user : null;
        }
    } catch (e) {
        currentUser = null;
    }
    renderAuthHeader();
}

function isAdminUser() {
    return Boolean(currentUser && currentUser.role === 'admin');
}

function renderAuthHeader() {
    const container = document.getElementById('auth-header-controls');
    if (!container) return;

    if (currentUser) {
        const label = escapeHtml(currentUser.company_name || currentUser.full_name || currentUser.email);
        const adminLink = isAdminUser()
            ? `<a href="/admin/dashboard" class="auth-pill-btn" style="text-decoration:none;"><i class="fas fa-shield-halved"></i> Admin</a>`
            : '';
        container.innerHTML = `
            <span class="auth-user-badge"><i class="fas fa-user-check"></i> ${label}</span>
            ${adminLink}
            <button type="button" class="auth-pill-btn" onclick="logoutUser()">
                <i class="fas fa-sign-out-alt"></i> Sign Out
            </button>
        `;
        const pdfCompany = document.getElementById('pdf-company-name');
        if (pdfCompany && !pdfCompany.value && currentUser.company_name) {
            pdfCompany.value = currentUser.company_name;
        }
    } else {
        container.innerHTML = `
            <button type="button" class="auth-pill-btn" onclick="openAuthModal('login')">
                <i class="fas fa-user-circle"></i> Sign In
            </button>
        `;
    }
}

function openAuthModal(mode = 'login') {
    const modal = document.getElementById('auth-modal');
    if (!modal) return;
    switchAuthTab(mode);
    const errEl = document.getElementById('auth-error-msg');
    if (errEl) {
        errEl.textContent = '';
        errEl.classList.add('hidden');
    }
    modal.classList.remove('hidden');
}

function closeAuthModal() {
    const modal = document.getElementById('auth-modal');
    if (modal) modal.classList.add('hidden');
}

function switchAuthTab(mode) {
    const allowed = ['login', 'register', 'forgot', 'reset'];
    authModalMode = allowed.includes(mode) ? mode : 'login';

    const loginTab = document.getElementById('auth-tab-login');
    const regTab = document.getElementById('auth-tab-register');
    const forgotTab = document.getElementById('auth-tab-forgot');
    const regFields = document.getElementById('auth-register-fields');
    const emailGroup = document.getElementById('auth-email-group');
    const passGroup = document.getElementById('auth-password-group');
    const resetFields = document.getElementById('auth-reset-fields');
    const forgotLinkWrap = document.getElementById('auth-forgot-link-wrap');
    const submitBtn = document.getElementById('auth-submit-btn');
    const titleEl = document.getElementById('auth-modal-title');
    const fullNameInput = document.getElementById('auth-full-name');
    const emailInput = document.getElementById('auth-email');
    const passwordInput = document.getElementById('auth-password');
    const resetTokenInput = document.getElementById('auth-reset-token');
    const newPasswordInput = document.getElementById('auth-new-password');
    const errEl = document.getElementById('auth-error-msg');
    const okEl = document.getElementById('auth-success-msg');

    errEl?.classList.add('hidden');
    okEl?.classList.add('hidden');

    loginTab?.classList.toggle('active', authModalMode === 'login');
    regTab?.classList.toggle('active', authModalMode === 'register');
    forgotTab?.classList.toggle('active', authModalMode === 'forgot' || authModalMode === 'reset');

    regFields?.classList.toggle('hidden', authModalMode !== 'register');
    emailGroup?.classList.toggle('hidden', authModalMode === 'reset');
    passGroup?.classList.toggle('hidden', authModalMode === 'forgot' || authModalMode === 'reset');
    resetFields?.classList.toggle('hidden', authModalMode !== 'reset');
    forgotLinkWrap?.classList.toggle('hidden', authModalMode !== 'login');

    if (fullNameInput) fullNameInput.required = authModalMode === 'register';
    if (emailInput) emailInput.required = authModalMode !== 'reset';
    if (passwordInput) passwordInput.required = authModalMode === 'login' || authModalMode === 'register';
    if (resetTokenInput) resetTokenInput.required = authModalMode === 'reset';
    if (newPasswordInput) newPasswordInput.required = authModalMode === 'reset';

    if (authModalMode === 'register') {
        if (submitBtn) submitBtn.textContent = 'Create Account';
        if (titleEl) titleEl.innerHTML = '<i class="fas fa-user-plus"></i> Create Contractor Account';
    } else if (authModalMode === 'forgot') {
        if (submitBtn) submitBtn.textContent = 'Request Reset Token';
        if (titleEl) titleEl.innerHTML = '<i class="fas fa-key"></i> Reset Password';
    } else if (authModalMode === 'reset') {
        if (submitBtn) submitBtn.textContent = 'Update Password';
        if (titleEl) titleEl.innerHTML = '<i class="fas fa-key"></i> Set New Password';
    } else {
        if (submitBtn) submitBtn.textContent = 'Sign In';
        if (titleEl) titleEl.innerHTML = '<i class="fas fa-user-shield"></i> Sign In to Your Workspace';
    }
}

async function handleAuthSubmit(event) {
    event.preventDefault();
    const errEl = document.getElementById('auth-error-msg');
    const okEl = document.getElementById('auth-success-msg');
    const submitBtn = document.getElementById('auth-submit-btn');

    if (errEl) errEl.classList.add('hidden');
    if (okEl) okEl.classList.add('hidden');
    if (submitBtn) submitBtn.disabled = true;

    try {
        if (authModalMode === 'forgot') {
            const email = document.getElementById('auth-email').value.trim();
            const res = await fetch(`${API_BASE}/auth/forgot-password`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email }),
            });
            const data = await res.json();
            if (!res.ok) {
                if (errEl) {
                    errEl.textContent = data.error || 'Could not request reset';
                    errEl.classList.remove('hidden');
                }
                return;
            }
            switchAuthTab('reset');
            if (data.dev_reset_token) {
                document.getElementById('auth-reset-token').value = data.dev_reset_token;
            }
            if (okEl) {
                okEl.textContent = data.message || 'Check your email for the reset token.';
                okEl.classList.remove('hidden');
            }
            return;
        }

        if (authModalMode === 'reset') {
            const token = document.getElementById('auth-reset-token').value.trim();
            const new_password = document.getElementById('auth-new-password').value;
            const res = await fetch(`${API_BASE}/auth/reset-password`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ token, new_password }),
            });
            const data = await res.json();
            if (!res.ok) {
                if (errEl) {
                    errEl.textContent = data.error || 'Reset failed';
                    errEl.classList.remove('hidden');
                }
                return;
            }
            switchAuthTab('login');
            if (okEl) {
                okEl.textContent = data.message || 'Password updated. Sign in below.';
                okEl.classList.remove('hidden');
            }
            return;
        }

        const email = document.getElementById('auth-email').value.trim();
        const password = document.getElementById('auth-password').value;
        const payload = { email, password };
        if (authModalMode === 'register') {
            payload.full_name = document.getElementById('auth-full-name').value.trim();
            payload.company_name = document.getElementById('auth-company-name').value.trim();
        }

        const res = await fetch(`${API_BASE}/auth/${authModalMode}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) {
            if (errEl) {
                errEl.textContent = data.error || 'Authentication failed';
                errEl.classList.remove('hidden');
            }
            return;
        }
        currentUser = data.user;
        renderAuthHeader();
        closeAuthModal();
        loadDashboard();
        if (document.getElementById('projects')?.classList.contains('active')) loadProjects();
        if (document.getElementById('history')?.classList.contains('active')) loadHistory();
        if (document.getElementById('live-rates')?.classList.contains('active')) loadRatesForRegion();
        if (document.getElementById('transport-tender')?.classList.contains('active') && typeof loadSavedTenders === 'function') loadSavedTenders();
    } catch (e) {
        if (errEl) {
            errEl.textContent = 'Connection error. Please try again.';
            errEl.classList.remove('hidden');
        }
    } finally {
        if (submitBtn) submitBtn.disabled = false;
    }
}

async function logoutUser() {
    try {
        await fetch(`${API_BASE}/auth/logout`, { method: 'POST' });
    } catch (e) {
        // Ignore network errors on logout
    }
    currentUser = null;
    renderAuthHeader();
    loadDashboard();
    if (document.getElementById('projects')?.classList.contains('active')) loadProjects();
    if (document.getElementById('history')?.classList.contains('active')) loadHistory();
    if (document.getElementById('live-rates')?.classList.contains('active')) loadRatesForRegion();
}

// Chart instances storage
let chartInstances = {};

// Indian States and Districts for Location Autocomplete
const indianLocations = [
    // Major Cities
    "Mumbai, Maharashtra", "Delhi, NCT", "Bangalore, Karnataka", "Hyderabad, Telangana",
    "Chennai, Tamil Nadu", "Kolkata, West Bengal", "Pune, Maharashtra", "Ahmedabad, Gujarat",
    "Jaipur, Rajasthan", "Lucknow, Uttar Pradesh", "Kanpur, Uttar Pradesh", "Nagpur, Maharashtra",
    "Indore, Madhya Pradesh", "Thane, Maharashtra", "Bhopal, Madhya Pradesh", "Visakhapatnam, Andhra Pradesh",
    "Patna, Bihar", "Vadodara, Gujarat", "Ghaziabad, Uttar Pradesh", "Ludhiana, Punjab",
    "Agra, Uttar Pradesh", "Nashik, Maharashtra", "Faridabad, Haryana", "Meerut, Uttar Pradesh",
    "Rajkot, Gujarat", "Varanasi, Uttar Pradesh", "Srinagar, Jammu & Kashmir", "Aurangabad, Maharashtra",
    "Dhanbad, Jharkhand", "Amritsar, Punjab", "Allahabad, Uttar Pradesh", "Ranchi, Jharkhand",
    "Howrah, West Bengal", "Coimbatore, Tamil Nadu", "Jabalpur, Madhya Pradesh", "Gwalior, Madhya Pradesh",
    "Vijayawada, Andhra Pradesh", "Jodhpur, Rajasthan", "Madurai, Tamil Nadu", "Raipur, Chhattisgarh",
    "Kota, Rajasthan", "Chandigarh, Punjab", "Guwahati, Assam", "Solapur, Maharashtra",
    "Hubli, Karnataka", "Tiruchirappalli, Tamil Nadu", "Bareilly, Uttar Pradesh", "Mysore, Karnataka",
    "Tiruppur, Tamil Nadu", "Gurgaon, Haryana", "Aligarh, Uttar Pradesh", "Jalandhar, Punjab",
    "Bhubaneswar, Odisha", "Salem, Tamil Nadu", "Warangal, Telangana", "Guntur, Andhra Pradesh",
    "Bhiwandi, Maharashtra", "Saharanpur, Uttar Pradesh", "Gorakhpur, Uttar Pradesh", "Bikaner, Rajasthan",
    "Amravati, Maharashtra", "Noida, Uttar Pradesh", "Jamshedpur, Jharkhand", "Bhilai, Chhattisgarh",
    "Cuttack, Odisha", "Firozabad, Uttar Pradesh", "Kochi, Kerala", "Nellore, Andhra Pradesh",
    "Bhavnagar, Gujarat", "Dehradun, Uttarakhand", "Durgapur, West Bengal", "Asansol, West Bengal",
    "Rourkela, Odisha", "Nanded, Maharashtra", "Kolhapur, Maharashtra", "Ajmer, Rajasthan",
    "Akola, Maharashtra", "Gulbarga, Karnataka", "Jamnagar, Gujarat", "Ujjain, Madhya Pradesh",
    "Loni, Uttar Pradesh", "Siliguri, West Bengal", "Jhansi, Uttar Pradesh", "Ulhasnagar, Maharashtra",
    "Jammu, Jammu & Kashmir", "Sangli, Maharashtra", "Mangalore, Karnataka", "Erode, Tamil Nadu",
    "Belgaum, Karnataka", "Ambattur, Tamil Nadu", "Tirunelveli, Tamil Nadu", "Malegaon, Maharashtra",
    "Gaya, Bihar", "Jalgaon, Maharashtra", "Udaipur, Rajasthan", "Maheshtala, West Bengal",
    // Districts and smaller cities
    "Thanjavur, Tamil Nadu", "Dindigul, Tamil Nadu", "Vellore, Tamil Nadu", "Rajahmundry, Andhra Pradesh",
    "Tirupati, Andhra Pradesh", "Kakinada, Andhra Pradesh", "Anantapur, Andhra Pradesh",
    "Kurnool, Andhra Pradesh", "Kadapa, Andhra Pradesh", "Tinsukia, Assam", "Dibrugarh, Assam",
    "Silchar, Assam", "Jorhat, Assam", "Muzaffarpur, Bihar", "Bhagalpur, Bihar", "Darbhanga, Bihar",
    "Arrah, Bihar", "Begusarai, Bihar", "Bilaspur, Chhattisgarh", "Korba, Chhattisgarh",
    "Durg, Chhattisgarh", "Rajnandgaon, Chhattisgarh", "Panaji, Goa", "Margao, Goa", "Vasco, Goa",
    "Surat, Gujarat", "Gandhinagar, Gujarat", "Junagadh, Gujarat", "Anand, Gujarat", "Navsari, Gujarat",
    "Morbi, Gujarat", "Nadiad, Gujarat", "Surendranagar, Gujarat", "Bharuch, Gujarat",
    "Rohtak, Haryana", "Hisar, Haryana", "Panipat, Haryana", "Karnal, Haryana", "Sonipat, Haryana",
    "Yamunanagar, Haryana", "Panchkula, Haryana", "Bhiwani, Haryana", "Sirsa, Haryana",
    "Shimla, Himachal Pradesh", "Mandi, Himachal Pradesh", "Dharamshala, Himachal Pradesh",
    "Solan, Himachal Pradesh", "Bokaro, Jharkhand", "Deoghar, Jharkhand", "Hazaribagh, Jharkhand",
    "Giridih, Jharkhand", "Belgavi, Karnataka", "Davangere, Karnataka", "Bellary, Karnataka",
    "Bijapur, Karnataka", "Shimoga, Karnataka", "Tumkur, Karnataka", "Raichur, Karnataka",
    "Bidar, Karnataka", "Hospet, Karnataka", "Thiruvananthapuram, Kerala", "Kozhikode, Kerala",
    "Thrissur, Kerala", "Kollam, Kerala", "Palakkad, Kerala", "Alappuzha, Kerala", "Kannur, Kerala",
    "Kottayam, Kerala", "Malappuram, Kerala", "Guna, Madhya Pradesh", "Sagar, Madhya Pradesh",
    "Dewas, Madhya Pradesh", "Satna, Madhya Pradesh", "Ratlam, Madhya Pradesh", "Rewa, Madhya Pradesh",
    "Murwara, Madhya Pradesh", "Singrauli, Madhya Pradesh", "Burhanpur, Madhya Pradesh",
    "Ahmednagar, Maharashtra", "Latur, Maharashtra", "Dhule, Maharashtra", "Ichalkaranji, Maharashtra",
    "Parbhani, Maharashtra", "Panvel, Maharashtra", "Satara, Maharashtra", "Beed, Maharashtra",
    "Yavatmal, Maharashtra", "Imphal, Manipur", "Shillong, Meghalaya", "Aizawl, Mizoram",
    "Kohima, Nagaland", "Dimapur, Nagaland", "Berhampur, Odisha", "Sambalpur, Odisha",
    "Balasore, Odisha", "Puri, Odisha", "Bathinda, Punjab", "Pathankot, Punjab", "Moga, Punjab",
    "Abohar, Punjab", "Malerkotla, Punjab", "Khanna, Punjab", "Phagwara, Punjab",
    "Alwar, Rajasthan", "Bharatpur, Rajasthan", "Sikar, Rajasthan", "Pali, Rajasthan",
    "Sri Ganganagar, Rajasthan", "Bhilwara, Rajasthan", "Kishangarh, Rajasthan", "Beawar, Rajasthan",
    "Hanumangarh, Rajasthan", "Gangtok, Sikkim", "Tiruvallur, Tamil Nadu", "Cuddalore, Tamil Nadu",
    "Kanchipuram, Tamil Nadu", "Nagercoil, Tamil Nadu", "Karaikudi, Tamil Nadu", "Neyveli, Tamil Nadu",
    "Kumbakonam, Tamil Nadu", "Karimnagar, Telangana", "Nizamabad, Telangana", "Khammam, Telangana",
    "Ramagundam, Telangana", "Mahbubnagar, Telangana", "Nalgonda, Telangana", "Adilabad, Telangana",
    "Agartala, Tripura", "Moradabad, Uttar Pradesh", "Mathura, Uttar Pradesh", "Shahjahanpur, Uttar Pradesh",
    "Rampur, Uttar Pradesh", "Muzaffarnagar, Uttar Pradesh", "Etawah, Uttar Pradesh", "Mirzapur, Uttar Pradesh",
    "Budaun, Uttar Pradesh", "Haridwar, Uttarakhand", "Haldwani, Uttarakhand", "Roorkee, Uttarakhand",
    "Rudrapur, Uttarakhand", "Kashipur, Uttarakhand", "Durgapur, West Bengal", "Bardhaman, West Bengal",
    "Kharagpur, West Bengal", "Haldia, West Bengal", "English Bazar, West Bengal", "Baharampur, West Bengal",
    "Habra, West Bengal", "Itanagar, Arunachal Pradesh", "Port Blair, Andaman & Nicobar",
    "Silvassa, Dadra & Nagar Haveli", "Daman, Daman & Diu", "Kavaratti, Lakshadweep", "Puducherry, Puducherry"
];

// Function to filter locations based on input
function filterLocations(input) {
    const searchTerm = input.toLowerCase().trim();
    if (searchTerm.length < 2) return [];

    return indianLocations.filter(location =>
        location.toLowerCase().includes(searchTerm)
    ).slice(0, 10); // Limit to 10 suggestions
}

// Location Autocomplete Setup
const locationInput = document.getElementById('location');
const locationSuggestions = document.getElementById('location-suggestions');
const selectedLocationDiv = document.getElementById('selected-location');
const locationText = document.getElementById('location-text');

if (locationInput && locationSuggestions) {
    locationInput.addEventListener('input', (e) => {
        const value = e.target.value;
        const matches = filterLocations(value);

        if (matches.length > 0 && value.length >= 2) {
            locationSuggestions.innerHTML = matches.map(loc =>
                `<div class="suggestion-item" data-value="${escapeHtml(loc)}">
                    <i class="fas fa-map-marker-alt"></i> ${escapeHtml(loc)}
                </div>`
            ).join('');
            locationSuggestions.classList.remove('hidden');
        } else {
            locationSuggestions.classList.add('hidden');
        }

        // Update display
        if (value.length > 0) {
            selectedLocationDiv.classList.remove('hidden');
            locationText.textContent = value;
        } else {
            selectedLocationDiv.classList.add('hidden');
        }
    });

    locationSuggestions.addEventListener('click', (e) => {
        const item = e.target.closest('.suggestion-item');
        if (item) {
            const value = item.dataset.value;
            locationInput.value = value;
            locationSuggestions.classList.add('hidden');
            selectedLocationDiv.classList.remove('hidden');
            locationText.textContent = value;
        }
    });

    // Hide suggestions when clicking outside
    document.addEventListener('click', (e) => {
        if (!e.target.closest('.location-group')) {
            locationSuggestions.classList.add('hidden');
        }
    });

    // Show suggestions on focus if there's input
    locationInput.addEventListener('focus', (e) => {
        if (e.target.value.length >= 2) {
            const matches = filterLocations(e.target.value);
            if (matches.length > 0) {
                locationSuggestions.innerHTML = matches.map(loc =>
                    `<div class="suggestion-item" data-value="${escapeHtml(loc)}">
                        <i class="fas fa-map-marker-alt"></i> ${escapeHtml(loc)}
                    </div>`
                ).join('');
                locationSuggestions.classList.remove('hidden');
            }
        }
    });
}

// Work Name Input Handler
const workNameInput = document.getElementById('work_name');
const workNameDisplay = document.getElementById('work-name-display');
const workNameText = document.getElementById('work-name-text');

if (workNameInput) {
    workNameInput.addEventListener('input', (e) => {
        const value = e.target.value.trim();
        if (value.length > 0) {
            workNameDisplay.classList.remove('hidden');
            workNameText.textContent = value;
        } else {
            workNameDisplay.classList.add('hidden');
        }
    });
}

// Smart Project Detection - Keywords mapping
const projectKeywords = {
    infrastructure: [
        'road', 'highway', 'bridge', 'flyover', 'metro', 'railway', 'station',
        'airport', 'port', 'dam', 'canal', 'pipeline', 'tunnel', 'expressway',
        'overpass', 'underpass', 'sewage', 'drainage', 'water supply', 'power plant',
        'substation', 'transmission', 'telecom tower', 'cograte', 'culvert', 'pavement',
        'footpath', 'sidewalk', 'street', 'lane', 'path', 'nala', 'drain'
    ],
    residential: [
        'house', 'home', 'apartment', 'flat', 'villa', 'bungalow', 'township',
        'bhk', '1bhk', '2bhk', '3bhk', '4bhk', 'duplex', 'penthouse', 'residential',
        'housing', 'colony', 'society', 'condo', 'condominium', 'row house', 'quarters',
        'hostel', 'dormitory', 'dwelling'
    ],
    commercial: [
        'mall', 'shopping', 'office', 'tower', 'complex', 'plaza', 'center',
        'centre', 'hotel', 'resort', 'restaurant', 'showroom', 'retail', 'store',
        'supermarket', 'hypermarket', 'multiplex', 'cinema', 'theater', 'bank',
        'hospital', 'clinic', 'school', 'college', 'university', 'institute',
        'building', 'bhawan', 'bhavan', 'community hall', 'auditorium', 'library'
    ],
    industrial: [
        'factory', 'plant', 'warehouse', 'godown', 'manufacturing', 'industry',
        'industrial', 'mill', 'refinery', 'steel', 'cement', 'textile', 'pharma',
        'chemical', 'automotive', 'assembly', 'processing', 'storage', 'logistics',
        'cold storage', 'sez', 'industrial park'
    ]
};

// Keywords that indicate NO floors needed (non-building infrastructure)
const noFloorsKeywords = [
    'road', 'highway', 'bridge', 'flyover', 'expressway', 'overpass', 'underpass',
    'tunnel', 'canal', 'pipeline', 'drain', 'drainage', 'sewage', 'nala', 'culvert',
    'pavement', 'footpath', 'sidewalk', 'street', 'lane', 'path', 'dam', 'embankment',
    'retaining wall', 'boundary wall', 'compound wall', 'fencing', 'water tank',
    'overhead tank', 'sump', 'borewell', 'tubewell', 'handpump', 'transmission line',
    'power line', 'telecom tower', 'signal', 'traffic'
];

// Function to check if floors field should be shown
function shouldShowFloorsField(projectName, projectType) {
    const name = projectName.toLowerCase();

    // Check if any no-floors keyword is present
    for (const keyword of noFloorsKeywords) {
        if (name.includes(keyword)) {
            return false;
        }
    }

    // If project type is infrastructure, check if it's a building type
    if (projectType === 'infrastructure') {
        // Some infrastructure can be buildings (like stations, airports terminals)
        const buildingInfraKeywords = ['station', 'terminal', 'airport', 'port', 'bus stand', 'depot'];
        for (const keyword of buildingInfraKeywords) {
            if (name.includes(keyword)) {
                return true;
            }
        }
        return false;
    }

    return true; // Show floors for residential, commercial, industrial by default
}

// Function to toggle floors field visibility
function toggleFloorsField(show) {
    const floorsGroup = document.getElementById('num_floors')?.closest('.form-group');
    if (floorsGroup) {
        if (show) {
            floorsGroup.style.display = '';
            floorsGroup.classList.remove('hidden');
        } else {
            floorsGroup.style.display = 'none';
            floorsGroup.classList.add('hidden');
            // Reset to 1 when hidden
            document.getElementById('num_floors').value = 1;
        }
    }
}

// Default parameters for each project type
const defaultParams = {
    infrastructure: {
        complexity_level: 'high',
        num_floors: 1,
        material_quality: 'standard',
        suggested_area: 5000,
        suggested_workers: 30,
        suggested_duration: 180
    },
    residential: {
        complexity_level: 'medium',
        num_floors: 2,
        material_quality: 'standard',
        suggested_area: 2500,
        suggested_workers: 15,
        suggested_duration: 120
    },
    commercial: {
        complexity_level: 'medium',
        num_floors: 3,
        material_quality: 'standard',
        suggested_area: 15000,
        suggested_workers: 40,
        suggested_duration: 240
    },
    industrial: {
        complexity_level: 'medium',
        num_floors: 1,
        material_quality: 'economy',
        suggested_area: 25000,
        suggested_workers: 35,
        suggested_duration: 180
    }
};

// Detect project type from name
function detectProjectType(projectName) {
    const name = projectName.toLowerCase();
    for (const [type, keywords] of Object.entries(projectKeywords)) {
        for (const keyword of keywords) {
            if (name.includes(keyword)) {
                return { type, matchedKeyword: keyword };
            }
        }
    }
    return null;
}

// Smart detection input handler
const projectNameInput = document.getElementById('project_name');
if (projectNameInput) {
    projectNameInput.addEventListener('input', (e) => {
        const name = e.target.value;
        const detectedInfo = document.getElementById('detected-info');
        const detectedType = document.getElementById('detected-type');
        const projectTypeSelect = document.getElementById('project_type');

        if (name.length < 3) {
            detectedInfo.classList.add('hidden');
            // Show floors by default when no detection
            toggleFloorsField(true);
            return;
        }

        const detection = detectProjectType(name);
        if (detection) {
            detectedInfo.classList.remove('hidden');
            detectedType.textContent = detection.type.charAt(0).toUpperCase() + detection.type.slice(1) +
                                       ` (matched: "${detection.matchedKeyword}")`;

            // Auto-fill form fields
            projectTypeSelect.value = detection.type;

            const params = defaultParams[detection.type];
            document.getElementById('complexity_level').value = params.complexity_level;
            document.getElementById('material_quality').value = params.material_quality;

            // Toggle floors field based on project type
            const showFloors = shouldShowFloorsField(name, detection.type);
            toggleFloorsField(showFloors);

            if (showFloors) {
                document.getElementById('num_floors').value = params.num_floors;
            }

            // Only update if values are default
            const areaInput = document.getElementById('total_area_sqft');
            const workersInput = document.getElementById('num_workers');
            const durationInput = document.getElementById('planned_duration_days');

            if (areaInput.value === '10000') areaInput.value = params.suggested_area;
            if (workersInput.value === '20') workersInput.value = params.suggested_workers;
            if (durationInput.value === '180') durationInput.value = params.suggested_duration;
        } else {
            detectedInfo.classList.add('hidden');
            // Check work name field as well for floors toggle
            const workName = document.getElementById('work_name')?.value || '';
            const currentType = projectTypeSelect.value;
            const showFloors = shouldShowFloorsField(name + ' ' + workName, currentType);
            toggleFloorsField(showFloors);
        }
    });
}

// Also check work name input for floors toggle
const workNameInputForFloors = document.getElementById('work_name');
if (workNameInputForFloors) {
    workNameInputForFloors.addEventListener('input', (e) => {
        const workName = e.target.value;
        const projectName = document.getElementById('project_name')?.value || '';
        const projectType = document.getElementById('project_type')?.value || 'commercial';
        const combinedName = workName + ' ' + projectName;

        const showFloors = shouldShowFloorsField(combinedName, projectType);
        toggleFloorsField(showFloors);
    });
}

// Also toggle on project type change
const projectTypeSelect = document.getElementById('project_type');
if (projectTypeSelect) {
    projectTypeSelect.addEventListener('change', (e) => {
        const projectType = e.target.value;
        const workName = document.getElementById('work_name')?.value || '';
        const projectName = document.getElementById('project_name')?.value || '';
        const combinedName = workName + ' ' + projectName;

        const showFloors = shouldShowFloorsField(combinedName, projectType);
        toggleFloorsField(showFloors);
    });
}

// DOM Elements
const tabButtons = document.querySelectorAll('.tab-btn');
const tabContents = document.querySelectorAll('.tab-content');

// Tab Navigation
tabButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        const tabId = btn.dataset.tab;
        switchToTab(tabId);
    });
});

function switchToTab(tabId) {
    // Update active states
    tabButtons.forEach(b => b.classList.remove('active'));
    tabContents.forEach(c => c.classList.remove('active'));

    document.querySelector(`[data-tab="${tabId}"]`).classList.add('active');
    document.getElementById(tabId).classList.add('active');

    // Load data for the tab
    if (tabId === 'dashboard') loadDashboard();
    if (tabId === 'projects') loadProjects();
    if (tabId === 'history') loadHistory();
    if (tabId === 'analytics') loadAnalytics();
    if (tabId === 'material-calc' && typeof initMaterialCalc === 'function') initMaterialCalc();
    if (tabId === 'transport-tender' && typeof loadSavedTenders === 'function') loadSavedTenders();
}


// Format currency in Indian Rupees
function formatCurrency(amount) {
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        minimumFractionDigits: 0,
        maximumFractionDigits: 0
    }).format(amount);
}

function formatCurrencyShort(amount) {
    if (amount >= 10000000) return `₹${(amount / 10000000).toFixed(1)}Cr`;
    if (amount >= 100000) return `₹${(amount / 100000).toFixed(1)}L`;
    return formatCurrency(amount);
}


// Initialize
document.addEventListener('DOMContentLoaded', async () => {
    // Initialize language (Hindi/Tamil/English)
    if (typeof initLanguage === 'function') {
        initLanguage();
    }

    // Load authenticated user session then dashboard
    await loadAuthState();
    loadDashboard();

    // Load rates when tab is clicked
    const ratesTab = document.querySelector('[data-tab="live-rates"]');
    if (ratesTab) {
        ratesTab.addEventListener('click', () => {
            setTimeout(() => {
                loadRatesForRegion();
                loadCrowdsourcedPrices();
            }, 100);
        });
    }

    // Close modal on outside click
    const modal = document.getElementById('report-price-modal');
    if (modal) {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) closeReportPriceModal();
        });
    }
});

