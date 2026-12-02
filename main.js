document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("locate-btn");
  if (!button) return;
  const message = document.getElementById("location-message");
  const lat = document.getElementById("latitude");
  const lng = document.getElementById("longitude");
  button.addEventListener("click", () => {
    if (!navigator.geolocation) {
      message.textContent = "GPS is not supported by this browser. You can enter the address manually.";
      return;
    }
    button.disabled = true;
    button.textContent = "Finding location…";
    message.textContent = "Waiting for location permission…";
    navigator.geolocation.getCurrentPosition(
      (position) => {
        lat.value = position.coords.latitude.toFixed(7);
        lng.value = position.coords.longitude.toFixed(7);
        message.textContent = `Location captured: ${lat.value}, ${lng.value}`;
        button.textContent = "Location added ✓";
        button.disabled = false;
      },
      (error) => {
        const messages = {
          1: "Location permission was denied. You can still submit the address.",
          2: "Your location could not be determined. Try again or enter the address.",
          3: "Location request timed out. Please try again."
        };
        message.textContent = messages[error.code] || "Could not get location. You can still submit the address.";
        button.textContent = "Try again";
        button.disabled = false;
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 }
    );
  });
});
