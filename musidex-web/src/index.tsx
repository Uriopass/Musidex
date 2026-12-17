import React from 'react';
import {createRoot} from 'react-dom/client';
import './index.css';
import {LoadBeforeApp} from './App';
import NoSleep from "@uriopass/nosleep.js";

createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
        <LoadBeforeApp/>
    </React.StrictMode>
);

let wakeLock: any = null;

// Function that attempts to request a wake lock.
const requestWakeLock = async () => {
    try {
        if ('wakeLock' in navigator) {
            // @ts-ignore
            wakeLock = await navigator.wakeLock.request('screen');
            wakeLock.addEventListener('release', () => {
                wakeLock = null;
            });
            console.log("screen lock acquired");
        }
    } catch (err) {
    }
};

const handleVisibilityChange = () => {
    if (wakeLock !== null && document.visibilityState === 'visible') {
        requestWakeLock();
    }
};

requestWakeLock();

document.addEventListener('visibilitychange', handleVisibilityChange);
document.addEventListener('fullscreenchange', handleVisibilityChange);

let noSleep = new NoSleep();
let enabled = false;

export function enableNoSleep() {
    if (!enabled) {
        console.log("no sleep using mute background video/audio enabled");
        enabled = true;
        noSleep.enable();
    }
}
