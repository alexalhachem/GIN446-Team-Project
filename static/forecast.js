const box = document.getElementById("forecast-days");
const lat = box.dataset.lat;
const long = box.dataset.long;
const spotKey = box.dataset.spot;

const marineUrl = "https://marine-api.open-meteo.com/v1/marine?latitude=" + lat +
  "&longitude=" + long +
  "&hourly=wave_height,swell_wave_height,swell_wave_period,swell_wave_direction" +
  "&timezone=Asia%2FBeirut&forecast_days=4&cell_selection=sea";

const windUrl = "https://api.open-meteo.com/v1/forecast?latitude=" + lat +
  "&longitude=" + long +
  "&hourly=wind_speed_10m,wind_direction_10m" +
  "&timezone=Asia%2FBeirut&forecast_days=4&wind_speed_unit=kmh";

function buildCharts(days) {
  days.forEach(function (day, index) {
    const canvas = document.getElementById("forecast-chart-" + index);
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
}

async function loadForecast() {
  try {
    const [m, w] = await Promise.all([fetch(marineUrl), fetch(windUrl)]);
    if (!m.ok || !w.ok) throw new Error("Open-Meteo " + m.status + " / " + w.status);
    const marine = (await m.json()).hourly;
    const wind = (await w.json()).hourly;

    const res = await fetch("/api/forecast/" + spotKey, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({marine: marine, wind: wind})
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error);

    box.innerHTML = data.html;
    buildCharts(data.days);
  } catch (e) {
    console.error(e);
    box.textContent = "Forecast service is unavailable. Try again later.";
  }
}

loadForecast();
