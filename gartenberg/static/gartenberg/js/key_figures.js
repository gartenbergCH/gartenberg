/* Zeichnet die Diagramme der Kennzahlenseiten aus den Daten in #key-figures-data (gartenberg/key_figures/charts.py). */
(function () {
    'use strict';
    const element = document.getElementById('key-figures-data');
    if (!element) {
        return;
    }
    // Auch bei Farbsehschwäche unterscheidbar; ab der siebten Linie zusätzlich andere Punktform
    const COLORS = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#8e5bc8', '#c8364e'];
    const SHAPES = ['circle', 'rect', 'triangle'];

    function draw(chart) {
        const last = chart.labels.length - 1;
        const isProvisional = function (index) { return chart.provisional && index === last; };
        const datasets = chart.series.map(function (series, i) {
            const color = COLORS[i % COLORS.length];
            return {
                label: series.label,
                data: series.values,
                borderColor: color,
                backgroundColor: color,
                borderWidth: 2,
                pointStyle: SHAPES[Math.floor(i / COLORS.length) % SHAPES.length],
                pointRadius: chart.labels.length > 60 ? 0 : 4,
                pointHitRadius: 8,
                // Zwischenstand: hohler Punkt, gestrichelte Verbindung
                pointBackgroundColor: function (context) { return isProvisional(context.dataIndex) ? '#fff' : color; },
                segment: {borderDash: function (context) { return isProvisional(context.p1DataIndex) ? [6, 4] : undefined; }}
            };
        });
        const ticks = chart.percent ? {callback: function (value) { return value + '%'; }} : {precision: 0};
        new Chart(document.getElementById(chart.id), {
            type: 'line',
            data: {labels: chart.labels, datasets: datasets},
            options: {
                animation: false,
                maintainAspectRatio: false,
                scales: {y: Object.assign({ticks: ticks}, chart.axis)},
                plugins: {
                    legend: {display: datasets.length > 1, position: 'bottom', labels: {usePointStyle: true, boxWidth: 8, boxHeight: 8}},
                    tooltip: {
                        callbacks: {
                            label: function (context) {
                                const text = chart.series[context.datasetIndex].texts[context.dataIndex];
                                return context.dataset.label + ': ' + text
                                    + (isProvisional(context.dataIndex) ? ' (Zwischenstand)' : '');
                            }
                        }
                    }
                }
            }
        });
    }

    [].concat(JSON.parse(element.textContent)).forEach(draw);
}());
