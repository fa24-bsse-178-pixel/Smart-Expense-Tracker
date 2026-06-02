/**
 * Smart Expense Tracker Charting Engine.
 * Configures dynamic Chart.js dashboards using JSON REST endpoints.
 * Integrates premium themed colors with smooth hover states.
 */

document.addEventListener('DOMContentLoaded', () => {
    // Render charts conditionally based on DOM elements availability
    initCategoryDistributionChart();
    initMonthlyTrendChart();
    initBudgetAdherenceChart();
    initFinancialScoreCircle();
});

/**
 * Doughnut Chart: current month spending breakdown by category.
 */
function initCategoryDistributionChart() {
    const ctx = document.getElementById('categoryDistributionChart');
    if (!ctx) return;

    fetch('/api/analytics/category-distribution')
        .then(res => res.json())
        .then(data => {
            if (data.values.length === 0) {
                // Incase of no data, render a placeholder state visual inside the card
                ctx.parentElement.innerHTML = `
                    <div class="text-center py-5 text-muted">
                        <i class="fas fa-chart-pie fa-3x mb-3 text-secondary"></i>
                        <p>No transactions added for this month yet.</p>
                    </div>
                `;
                return;
            }

            const chartColors = [
                '#8b5cf6', // Violet
                '#06b6d4', // Cyan
                '#10b981', // Mint
                '#f59e0b', // Amber
                '#ec4899', // Pink
                '#3b82f6', // Blue
                '#ef4444', // Crimson
                '#94a3b8'  // Slate
            ];

            new Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: data.labels,
                    datasets: [{
                        data: data.values,
                        backgroundColor: chartColors.slice(0, data.labels.length),
                        borderWidth: 1,
                        borderColor: 'rgba(255, 255, 255, 0.08)'
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom',
                            labels: {
                                color: getCSSBodyColor(),
                                font: { family: 'Outfit', size: 12 }
                            }
                        },
                        tooltip: {
                            backgroundColor: 'rgba(15, 23, 42, 0.95)',
                            titleFont: { family: 'Outfit', weight: 'bold' },
                            bodyFont: { family: 'Outfit' },
                            callbacks: {
                                label: function(context) {
                                    return ` $${context.raw.toFixed(2)}`;
                                }
                            }
                        }
                    },
                    cutout: '65%'
                }
            });
        })
        .catch(err => console.error("Chart load err:", err));
}

/**
 * Line Chart: MoM spending trend across the last 6 months.
 */
function initMonthlyTrendChart() {
    const ctx = document.getElementById('monthlyTrendChart');
    if (!ctx) return;

    fetch('/api/analytics/monthly-trend')
        .then(res => res.json())
        .then(data => {
            const bodyColor = getCSSBodyColor();
            
            // Create nice blue/cyan gradient background fill
            const canvasCtx = ctx.getContext('2d');
            const gradient = canvasCtx.createLinearGradient(0, 0, 0, 300);
            gradient.addColorStop(0, 'rgba(6, 182, 212, 0.25)');
            gradient.addColorStop(1, 'rgba(6, 182, 212, 0.0)');

            new Chart(ctx, {
                type: 'line',
                data: {
                    labels: data.labels,
                    datasets: [{
                        label: 'Monthly Outgoings',
                        data: data.values,
                        fill: true,
                        backgroundColor: gradient,
                        borderColor: '#06b6d4',
                        borderWidth: 3,
                        pointBackgroundColor: '#8b5cf6',
                        pointBorderColor: '#fff',
                        pointHoverRadius: 6,
                        tension: 0.35
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            backgroundColor: 'rgba(15, 23, 42, 0.95)',
                            titleFont: { family: 'Outfit', weight: 'bold' },
                            bodyFont: { family: 'Outfit' },
                            callbacks: {
                                label: function(context) {
                                    return ` Spend: $${context.raw.toFixed(2)}`;
                                }
                            }
                        }
                    },
                    scales: {
                        x: {
                            grid: { display: false },
                            ticks: { color: bodyColor, font: { family: 'Outfit' } }
                        },
                        y: {
                            grid: { color: 'rgba(255, 255, 255, 0.05)' },
                            ticks: { color: bodyColor, font: { family: 'Outfit' } }
                        }
                    }
                }
            });
        })
        .catch(err => console.error("Line Chart load err:", err));
}

/**
 * Bar Chart: comparison of budget category limits vs actual expenditure.
 */
function initBudgetAdherenceChart() {
    const ctx = document.getElementById('budgetAdherenceChart');
    if (!ctx) return;

    fetch('/api/analytics/budget-adherence')
        .then(res => res.json())
        .then(data => {
            if (data.categories.length === 0) {
                ctx.parentElement.innerHTML = `
                    <div class="text-center py-5 text-muted">
                        <i class="fas fa-tasks fa-3x mb-3 text-secondary"></i>
                        <p>Configure category limits in Budgets to visualize adherence.</p>
                    </div>
                `;
                return;
            }

            const bodyColor = getCSSBodyColor();

            new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: data.categories,
                    datasets: [
                        {
                            label: 'Budget Limit',
                            data: data.limits,
                            backgroundColor: 'rgba(139, 92, 246, 0.25)',
                            borderColor: '#8b5cf6',
                            borderWidth: 1.5,
                            borderRadius: 6
                        },
                        {
                            label: 'Actual Spent',
                            data: data.spent,
                            backgroundColor: 'rgba(6, 182, 212, 0.75)',
                            borderColor: '#06b6d4',
                            borderWidth: 1.5,
                            borderRadius: 6
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            labels: {
                                color: bodyColor,
                                font: { family: 'Outfit', size: 12 }
                            }
                        },
                        tooltip: {
                            backgroundColor: 'rgba(15, 23, 42, 0.95)',
                            titleFont: { family: 'Outfit', weight: 'bold' },
                            bodyFont: { family: 'Outfit' }
                        }
                    },
                    scales: {
                        x: {
                            grid: { display: false },
                            ticks: { color: bodyColor, font: { family: 'Outfit' } }
                        },
                        y: {
                            grid: { color: 'rgba(255, 255, 255, 0.05)' },
                            ticks: { color: bodyColor, font: { family: 'Outfit' } }
                        }
                    }
                }
            });
        })
        .catch(err => console.error("Bar Chart load err:", err));
}

/**
 * Animated SVG circle filler for financial score metrics.
 */
function initFinancialScoreCircle() {
    const circle = document.querySelector('.score-circle-progress');
    if (!circle) return;

    const score = parseInt(circle.getAttribute('data-score')) || 75;
    const maxOffset = 439.6; // 2 * PI * r (r=70)
    const strokeOffset = maxOffset - (score / 100) * maxOffset;

    setTimeout(() => {
        circle.style.strokeDashoffset = strokeOffset;
    }, 400);
}

/**
 * Helper to dynamically detect text colors based on the current theme mode
 */
function getCSSBodyColor() {
    return document.body.classList.contains('light-theme') ? '#475569' : '#94a3b8';
}
