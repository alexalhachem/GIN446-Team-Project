
document.addEventListener("DOMContentLoaded", function () {
    const days = window.forecastDays || [];

    days.forEach(function (day, index) {
        const canvas = document.getElementById(`forecast-chart-${index}`);

        if (!canvas || !day.hours || day.hours.length === 0) {
            return;
        }

        // Keep daytime hours, from 06:00 to 17:00.
        const hours = day.hours.filter(function (hour) {
            const hourNumber = Number(hour.time.substring(11, 13));
            return hourNumber >= 6 && hourNumber <= 17;
        });

        const labels = hours.map(function (hour) {
            return hour.time.substring(11, 16);
        });

        const waveHeights = hours.map(function (hour) {
            return hour.wave_height;
        });

        const swellHeights = hours.map(function (hour) {
            return hour.swell_height;
        });

        const windSpeeds = hours.map(function (hour) {
            return hour.wind_speed;
        });

        new Chart(canvas, {
            type: "line",

            data: {
                labels: labels,

                datasets: [
                    {
                        label: "Wave Height (m)",
                        data: waveHeights,
                        borderColor: "#2e74b5",
                        backgroundColor: "rgba(46, 116, 181, 0.12)",
                        borderWidth: 3,
                        tension: 0.35,
                        spanGaps: false
                    },
                    {
                        label: "Swell Height (m)",
                        data: swellHeights,
                        borderColor: "#16a6a1",
                        backgroundColor: "rgba(22, 166, 161, 0.10)",
                        borderWidth: 3,
                        tension: 0.35,
                        spanGaps: false
                    },
                    {
                        label: "Wind Speed (km/h)",
                        data: windSpeeds,
                        borderColor: "#e59b39",
                        backgroundColor: "rgba(229, 155, 57, 0.10)",
                        borderWidth: 3,
                        tension: 0.35,
                        spanGaps: false,
                        yAxisID: "windAxis"
                    }
                ]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,

                interaction: {
                    intersect: false,
                    mode: "index"
                },

                layout: {
                    padding: {
                        top: 5,
                        bottom: 5
                    }
                },

                plugins: {
                    legend: {
                        display: true,
                        position: "bottom",
                        align: "center",

                        labels: {
                            boxWidth: 12,
                            boxHeight: 12,
                            padding: 8,
                            usePointStyle: true,

                            font: {
                                size: 10
                            }
                        }
                    },

                    tooltip: {
                        enabled: true
                    }
                },

                scales: {
                    x: {
                        title: {
                            display: true,
                            text: "Time"
                        }
                    },

                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: "Height (m)"
                        }
                    },

                    windAxis: {
                        type: "linear",
                        position: "right",
                        beginAtZero: true,

                        title: {
                            display: true,
                            text: "Wind Speed (km/h)"
                        },

                        grid: {
                            drawOnChartArea: false
                        }
                    }
                }
            }
        });
    });
});
