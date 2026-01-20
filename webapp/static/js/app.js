// Pool Controller Web Application JavaScript

const API_BASE = '/api';

// Connection state
let connected = false;
let currentStatus = null;

// Tab navigation
function initTabs() {
    const tabs = document.querySelectorAll('.tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const tabId = tab.dataset.tab;

            // Update active tab button
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            // Update active content
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            document.getElementById(tabId).classList.add('active');
        });
    });
}

// Initialize app
document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initConnection();
    initLights();
    initTemperature();
    initFeatures();
    initSettings();

    // Check connection status on load
    checkConnectionStatus();
});

// Connection handling
function initConnection() {
    const connectBtn = document.getElementById('connectBtn');
    const settingsConnectBtn = document.getElementById('settingsConnectBtn');

    if (connectBtn) {
        connectBtn.addEventListener('click', () => {
            const host = document.getElementById('hostInput').value;
            const port = document.getElementById('portInput').value;
            connectToController(host, port);
        });
    }

    if (settingsConnectBtn) {
        settingsConnectBtn.addEventListener('click', () => {
            const host = document.getElementById('settingsHost').value;
            const port = document.getElementById('settingsPort').value;
            connectToController(host, port);
        });
    }
}

async function checkConnectionStatus() {
    try {
        const response = await fetch(`${API_BASE}/status`);
        const data = await response.json();

        if (data.connected) {
            connected = true;
            updateConnectionStatus(true);
            refreshAllData();
        } else {
            // Not connected, try to connect with defaults
            connectToController();
        }
    } catch (error) {
        console.error('Error checking connection:', error);
        // Try to connect anyway
        connectToController();
    }
}

async function connectToController(host = null, port = null) {
    try {
        const response = await fetch(`${API_BASE}/connect`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ host, port })
        });

        const data = await response.json();

        if (data.success) {
            connected = true;
            updateConnectionStatus(true);
            showToast('Connected to controller');
            refreshAllData();
        } else {
            connected = false;
            updateConnectionStatus(false);
            showToast(data.error || 'Failed to connect', 'error');
        }
    } catch (error) {
        connected = false;
        updateConnectionStatus(false);
        showToast('Connection error: ' + error.message, 'error');
    }
}

function updateConnectionStatus(isConnected) {
    const statusDot = document.querySelector('.status-dot');
    const statusText = document.querySelector('.status-text');

    if (isConnected) {
        statusDot.classList.remove('disconnected');
        statusDot.classList.add('connected');
        statusText.textContent = 'Connected';
    } else {
        statusDot.classList.remove('connected');
        statusDot.classList.add('disconnected');
        statusText.textContent = 'Disconnected';
    }

    // Show/hide dashboard cards based on connection
    document.getElementById('tempsCard').style.display = isConnected ? 'block' : 'none';
    document.getElementById('lightsCard').style.display = isConnected ? 'block' : 'none';
    document.getElementById('featuresCard').style.display = isConnected ? 'block' : 'none';
}

async function refreshAllData() {
    try {
        const response = await fetch(`${API_BASE}/status`);
        const status = await response.json();

        if (status.connected) {
            currentStatus = status;
            updateTemperatures(status.temperatures);
            updateLights(status.circuits);
            updateFeatures(status.circuits);
            updateStatusInfo(status);
        }
    } catch (error) {
        console.error('Error refreshing data:', error);
    }
}

// Temperature controls
function initTemperature() {
    const poolHeaterToggle = document.getElementById('poolHeaterToggle');
    const spaHeaterToggle = document.getElementById('spaHeaterToggle');
    const setPoolHeaterBtn = document.getElementById('setPoolHeaterBtn');
    const setSpaHeaterBtn = document.getElementById('setSpaHeaterBtn');

    if (poolHeaterToggle) {
        poolHeaterToggle.addEventListener('change', async (e) => {
            await setHeater('pool', e.target.checked);
        });
    }

    if (spaHeaterToggle) {
        spaHeaterToggle.addEventListener('change', async (e) => {
            await setHeater('spa', e.target.checked);
        });
    }

    if (setPoolHeaterBtn) {
        setPoolHeaterBtn.addEventListener('click', async () => {
            const temp = document.getElementById('poolHeaterSetpoint').value;
            await setHeater('pool', true, temp);
        });
    }

    if (setSpaHeaterBtn) {
        setSpaHeaterBtn.addEventListener('click', async () => {
            const temp = document.getElementById('spaHeaterSetpoint').value;
            await setHeater('spa', true, temp);
        });
    }
}

function updateTemperatures(temps) {
    if (!temps) return;

    // Pool temp
    if (temps.pool) {
        document.getElementById('poolTempCurrent').textContent = temps.pool.current || '--';
        document.getElementById('poolSetpoint').textContent = temps.pool.setpoint || '--';

        // Update heater toggle
        const poolHeaterToggle = document.getElementById('poolHeaterToggle');
        if (poolHeaterToggle && temps.pool.heat_state === 2) {
            poolHeaterToggle.checked = true;
        }

        // Update setpoint input
        document.getElementById('poolHeaterSetpoint').value = temps.pool.setpoint || 77;
    }

    // Spa temp
    if (temps.spa) {
        document.getElementById('spaTempCurrent').textContent = temps.spa.current || '--';
        document.getElementById('spaSetpoint').textContent = temps.spa.setpoint || '--';

        // Update heater toggle
        const spaHeaterToggle = document.getElementById('spaHeaterToggle');
        if (spaHeaterToggle && temps.spa.heat_state === 2) {
            spaHeaterToggle.checked = true;
        }

        // Update setpoint input
        document.getElementById('spaHeaterSetpoint').value = temps.spa.setpoint || 100;

        // Update heater badge
        const heaterState = document.getElementById('heaterState');
        const heaterBadge = document.getElementById('heaterBadge');
        if (temps.spa.heat_state === 2) {
            heaterState.textContent = 'Heating';
            heaterBadge.classList.add('active');
        } else {
            heaterState.textContent = 'Off';
            heaterBadge.classList.remove('active');
        }
    }

    // Air temp
    if (temps.air) {
        document.getElementById('airTempCurrent').textContent = temps.air;
    }
}

async function setHeater(body, state, temperature = null) {
    try {
        const endpoint = body === 'spa' ? '/api/heater/spa' : '/api/heater/pool';
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ state, temperature })
        });

        const data = await response.json();
        if (data.success) {
            showToast(`${body.charAt(0).toUpperCase() + body.slice(1)} heater ${state ? 'on' : 'off'}`);
            refreshAllData();
        } else {
            showToast(data.error || 'Failed to set heater', 'error');
        }
    } catch (error) {
        showToast('Error: ' + error.message, 'error');
    }
}

// Light controls
function initLights() {
    const poolLightToggle = document.getElementById('poolLightToggle');
    const spaLightToggle = document.getElementById('spaLightToggle');
    const colorBtns = document.querySelectorAll('.color-btn');

    if (poolLightToggle) {
        poolLightToggle.addEventListener('change', async (e) => {
            await toggleLight('pool', e.target.checked);
        });
    }

    if (spaLightToggle) {
        spaLightToggle.addEventListener('change', async (e) => {
            await toggleLight('spa', e.target.checked);
        });
    }

    colorBtns.forEach(btn => {
        btn.addEventListener('click', async () => {
            const color = btn.dataset.color;
            await setLightColor(color);
        });
    });
}

function updateLights(circuits) {
    if (!circuits) return;

    // Pool light
    const poolLight = circuits['Pool Light'];
    const poolLightToggle = document.getElementById('poolLightToggle');
    const poolLightStatus = document.getElementById('poolLightStatus');
    if (poolLight && poolLightToggle && poolLightStatus) {
        poolLightToggle.checked = poolLight.is_on;
        poolLightStatus.textContent = poolLight.is_on ? 'On' : 'Off';
        poolLightStatus.classList.toggle('active', poolLight.is_on);
    }

    // Spa light
    const spaLight = circuits['Spa Light'];
    const spaLightToggle = document.getElementById('spaLightToggle');
    const spaLightStatus = document.getElementById('spaLightStatus');
    if (spaLight && spaLightToggle && spaLightStatus) {
        spaLightToggle.checked = spaLight.is_on;
        spaLightStatus.textContent = spaLight.is_on ? 'On' : 'Off';
        spaLightStatus.classList.toggle('active', spaLight.is_on);
    }
}

async function toggleLight(location, state) {
    try {
        const response = await fetch(`/api/light/${location}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ state })
        });

        const data = await response.json();
        if (data.success) {
            showToast(`${location} light ${state ? 'on' : 'off'}`);
            refreshAllData();
        } else {
            showToast(data.error || 'Failed to toggle light', 'error');
        }
    } catch (error) {
        showToast('Error: ' + error.message, 'error');
    }
}

async function setLightColor(color) {
    try {
        const response = await fetch('/api/light/color', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ color })
        });

        const data = await response.json();
        if (data.success) {
            showToast(`Color set to ${color}`);

            // Update color preview
            const colorPreview = document.getElementById('colorPreview');
            const colorName = document.getElementById('colorName');
            const colorMap = {
                'blue': '#2196F3',
                'green': '#4CAF50',
                'red': '#F44336',
                'white': '#FFFFFF',
                'purple': '#9C27B0',
                'party': 'linear-gradient(45deg, #FF6B6B, #4ECDC4)',
                'romance': 'linear-gradient(45deg, #FF69B4, #FFB6C1)',
                'caribbean': 'linear-gradient(45deg, #00BCD4, #4DD0E1)',
                'american': 'linear-gradient(45deg, #F44336, #2196F3)',
                'sunset': 'linear-gradient(45deg, #FF5722, #FFC107)',
                'royal': 'linear-gradient(45deg, #673AB7, #9C27B0)'
            };

            if (colorPreview) {
                colorPreview.style.background = colorMap[color] || '#999';
            }
            if (colorName) {
                colorName.textContent = color.charAt(0).toUpperCase() + color.slice(1);
            }
        } else {
            showToast(data.error || 'Failed to set color', 'error');
        }
    } catch (error) {
        showToast('Error: ' + error.message, 'error');
    }
}

// Feature controls
function initFeatures() {
    // Features are loaded dynamically
}

function updateFeatures(circuits) {
    if (!circuits) return;

    // Update dashboard features
    const dashboardFeatures = document.getElementById('featuresDashboard');
    if (dashboardFeatures) {
        const features = Object.entries(circuits).filter(([name, data]) =>
            name.toLowerCase().includes('feature') ||
            name.toLowerCase().includes('aux') ||
            name.toLowerCase().includes('blower') ||
            name.toLowerCase().includes('cleaner') ||
            name.toLowerCase().includes('spillway') ||
            name.toLowerCase().includes('waterfall')
        );

        if (features.length > 0) {
            dashboardFeatures.innerHTML = '<div class="features-grid">';
            features.forEach(([name, data]) => {
                dashboardFeatures.innerHTML += `
                    <div class="feature-item" data-circuit-id="${data.id}">
                        <div class="feature-name">${name}</div>
                        <label class="switch">
                            <input type="checkbox" ${data.is_on ? 'checked' : ''} onchange="toggleCircuit(${data.id}, this.checked)">
                            <span class="slider"></span>
                        </label>
                    </div>
                `;
            });
            dashboardFeatures.innerHTML += '</div>';
        } else {
            dashboardFeatures.innerHTML = '<p>No features found</p>';
        }
    }

    // Update full features list
    const fullFeaturesList = document.getElementById('fullFeaturesList');
    if (fullFeaturesList) {
        fullFeaturesList.innerHTML = '<div class="features-grid">';
        Object.entries(circuits).forEach(([name, data]) => {
            fullFeaturesList.innerHTML += `
                <div class="feature-item" data-circuit-id="${data.id}">
                    <div class="feature-name">${name}</div>
                    <label class="switch">
                        <input type="checkbox" ${data.is_on ? 'checked' : ''} onchange="toggleCircuit(${data.id}, this.checked)">
                        <span class="slider"></span>
                    </label>
                </div>
            `;
        });
        fullFeaturesList.innerHTML += '</div>';
    }
}

async function toggleCircuit(circuitId, state) {
    try {
        const response = await fetch(`/api/circuit/${circuitId}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ state })
        });

        const data = await response.json();
        if (data.success) {
            showToast('Circuit updated');
            refreshAllData();
        } else {
            showToast(data.error || 'Failed to toggle circuit', 'error');
            refreshAllData(); // Revert UI
        }
    } catch (error) {
        showToast('Error: ' + error.message, 'error');
        refreshAllData(); // Revert UI
    }
}

// Settings
function initSettings() {
    const discoverBtn = document.getElementById('discoverBtn');
    if (discoverBtn) {
        discoverBtn.addEventListener('click', discoverControllers);
    }
}

async function discoverControllers() {
    const resultsDiv = document.getElementById('discoverResults');
    if (resultsDiv) {
        resultsDiv.innerHTML = '<p class="loading">Scanning network...</p>';
    }

    try {
        const response = await fetch(`${API_BASE}/discover`);
        const data = await response.json();

        if (resultsDiv) {
            if (data.devices && data.devices.length > 0) {
                resultsDiv.innerHTML = '<ul class="device-list">';
                data.devices.forEach(device => {
                    resultsDiv.innerHTML += `
                        <li class="device-item">
                            <strong>${device.name}</strong>
                            <span>${device.address}:${device.port}</span>
                            <button class="btn btn-small" onclick="connectToController('${device.address}', ${device.port})">Connect</button>
                        </li>
                    `;
                });
                resultsDiv.innerHTML += '</ul>';
            } else {
                resultsDiv.innerHTML = '<p>No controllers found</p>';
            }
        }
    } catch (error) {
        if (resultsDiv) {
            resultsDiv.innerHTML = '<p class="error">Discovery failed: ' + error.message + '</p>';
        }
    }
}

function updateStatusInfo(status) {
    const statusInfo = document.getElementById('statusInfo');
    if (statusInfo) {
        statusInfo.innerHTML = `
            <p><strong>Controller:</strong> ${status.controller?.model || 'Unknown'}</p>
            <p><strong>Version:</strong> ${status.controller?.version || 'Unknown'}</p>
            <p><strong>Address:</strong> ${status.controller?.address || 'Unknown'}</p>
            <p><strong>Temperature Unit:</strong> ${status.controller?.temperature_unit || '°F'}</p>
            <p><strong>Circuits:</strong> ${Object.keys(status.circuits || {}).length}</p>
        `;
    }
}

// Toast notifications
function showToast(message, type = 'success') {
    const toast = document.getElementById('toast');
    if (toast) {
        toast.textContent = message;
        toast.className = 'toast ' + type;
        toast.classList.add('show');

        setTimeout(() => {
            toast.classList.remove('show');
        }, 3000);
    }
}

// Make toggleCircuit available globally
window.toggleCircuit = toggleCircuit;
window.connectToController = connectToController;
