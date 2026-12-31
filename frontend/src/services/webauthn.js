// Browser WebAuthn platform authenticator + GPS geolocation helpers

function base64UrlToUint8Array(base64Url) {
  const padding = '='.repeat((4 - (base64Url.length % 4)) % 4);
  const base64 = (base64Url + padding).replace(/-/g, '+').replace(/_/g, '/');
  const raw = atob(base64);
  const output = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) output[i] = raw.charCodeAt(i);
  return output;
}

function bufferToBase64Url(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.byteLength; i++) binary += String.fromCharCode(bytes[i]);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export async function isPlatformBiometricSupported() {
  if (!window.PublicKeyCredential || !navigator.credentials) return false;
  try {
    return await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable();
  } catch {
    return false;
  }
}

export async function registerPasskey(options, deviceName) {
  const publicKey = {
    challenge: base64UrlToUint8Array(options.challenge),
    rp: options.rp,
    user: {
      id: new TextEncoder().encode(options.user.id),
      name: options.user.name,
      displayName: options.user.displayName
    },
    pubKeyCredParams: [
      { type: 'public-key', alg: -7 },   // ES256
      { type: 'public-key', alg: -257 }  // RS256
    ],
    authenticatorSelection: {
      authenticatorAttachment: 'platform',
      userVerification: 'required'
    },
    timeout: options.timeout || 60000
  };

  const cred = await navigator.credentials.create({ publicKey });
  return {
    challenge: options.challenge,
    credential_id: bufferToBase64Url(cred.rawId),
    public_key: bufferToBase64Url(cred.response.attestationObject),
    device_name: deviceName || navigator.platform || 'Mobile Device',
    platform: navigator.platform || 'Unknown',
    browser: navigator.userAgent.slice(0, 60)
  };
}

export async function getBiometricAssertion(options) {
  const publicKey = {
    challenge: base64UrlToUint8Array(options.challenge),
    timeout: options.timeout || 60000,
    userVerification: 'required',
    allowCredentials: (options.allowCredentials || []).map((c) => ({
      id: base64UrlToUint8Array(c.id),
      type: 'public-key',
      transports: c.transports || ['internal']
    }))
  };
  const assertion = await navigator.credentials.get({ publicKey });
  return {
    challenge: options.challenge,
    credential_id: bufferToBase64Url(assertion.rawId),
    signature: bufferToBase64Url(assertion.response.signature),
    authenticator_data: bufferToBase64Url(assertion.response.authenticatorData),
    client_data_json: bufferToBase64Url(assertion.response.clientDataJSON)
  };
}

export function getCurrentGPS() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      return reject(new Error('Geolocation is not supported by this browser.'));
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({
        latitude: pos.coords.latitude,
        longitude: pos.coords.longitude,
        accuracy_meters: Math.round(pos.coords.accuracy || 15)
      }),
      (err) => {
        if (err.code === 1) reject(new Error('Location permission denied. Enable GPS to mark attendance.'));
        else if (err.code === 2) reject(new Error('GPS position unavailable. Move outdoors or enable High Accuracy.'));
        else reject(new Error('GPS request timed out. Please try again.'));
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 }
    );
  });
}

export function haversineMeters(lat1, lng1, lat2, lng2) {
  const R = 6371000;
  const toRad = (d) => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return Math.round(R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
}
