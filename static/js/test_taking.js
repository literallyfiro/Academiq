let autoSaveInterval;

require.config({paths: {'vs': 'https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.36.1/min/vs'}});
require(['vs/editor/editor.main'], function () {
    let skip = false;
    if (CURRENT_CODE === null) {
        skip = true;
    }
    window.editor = monaco.editor.create(document.getElementById('editorContainer'), {
        value: skip ? "" : CURRENT_CODE,
        language: LANGUAGE_ALIAS,
        theme: 'vs-dark',
        automaticLayout: true,
        fontSize: 14,
        minimap: {enabled: false}
    });

    autoSaveInterval = setInterval(saveProgress, 30000);
});

const timerDisplay = document.getElementById('timer');

function updateTimer() {
    const mins = Math.floor(timeLeft / 60);
    const secs = timeLeft % 60;
    timerDisplay.textContent = `${mins}:${secs.toString().padStart(2, '0')}`;
}

updateTimer();
const timerInterval = setInterval(() => {
    timeLeft--;
    updateTimer();

    if (timeLeft <= 0) {
        clearInterval(timerInterval);
        clearInterval(autoSaveInterval);
        autoSubmit();
    }
}, 1000);

async function saveProgress(index) {
    if (!window.editor) return;

    const code = window.editor.getValue(index);
    try {
        await fetch(`/test-attempts/attempts/${ASSIGNMENT_ID}/save-progress`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                code_submitted: code
            })
        });
        console.log('Progress auto-saved');
    } catch (e) {
        console.error('Auto-save failed:', e);
    }
}

document.getElementById('submitBtn').addEventListener('click', async () => {
    if (!confirm("Are you sure you want to submit? This will end your attempt.")) return;
    await submitTest();
});

async function submitTest() {
    const code = window.editor.getValue();
    clearInterval(timerInterval);
    clearInterval(autoSaveInterval);

    try {
        const response = await fetch(`/test-attempts/attempts/${ASSIGNMENT_ID}/submit`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({code_submitted: code})
        });

        const result = await response.json();

        if (response.ok && result.success) {
            sessionStorage.removeItem('assignment_id');
            window.location.href = '/dashboard';
        } else {
            alert('Submission failed: ' + (result.message || 'Unknown error'));
        }
    } catch (e) {
        alert("Submission error: " + e.message);
    }
}

async function autoSubmit() {
    alert("Time is up! Your code is being submitted automatically.");
    await submitTest();
}

document.getElementById('abandonBtn').addEventListener('click', async () => {
    if (!confirm("Abandoning will count as an attempt with zero score. Proceed?")) return;

    clearInterval(timerInterval);
    clearInterval(autoSaveInterval);

    try {
        const response = await fetch(`/test-attempts/attempts/${ASSIGNMENT_ID}/abandon`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        const result = await response.json();

        if (response.ok && result.success) {
            sessionStorage.removeItem('assignment_id');
            window.location.href = '/dashboard';
        } else {
            alert('Failed to abandon: ' + (result.message || 'Unknown error'));
        }
    } catch (e) {
        alert("Error abandoning test: " + e.message);
    }
});

window.addEventListener('beforeunload', (e) => {
    // check if time is left and also that the action is not a submission or abandonment
    if (document.activeElement.id === 'submitBtn' || document.activeElement.id === 'abandonBtn') {
        return;
    }

    if (timeLeft > 0) {
        e.preventDefault();
        return '';
    }
});