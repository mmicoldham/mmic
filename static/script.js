/*
 * MMIC Digital Signage
 * Author: Ukasa
 * GitHub: https://github.com/mdukasa
 */

var myIndex = 0;
// Durations injected by Jinja via window.SLIDE_INTERVALS in the template.
// Falls back to a single 25-second interval if the variable is not present.
var slideIntervals = (window.SLIDE_INTERVALS && window.SLIDE_INTERVALS.length)
  ? window.SLIDE_INTERVALS
  : [25000];

function carousel() {
  var i;
  var x = document.getElementsByClassName("mySlides");
  for (i = 0; i < x.length; i++) {
    x[i].style.display = "none";
  }
  myIndex++;
  if (myIndex > x.length) {
    myIndex = 1;
  }
  x[myIndex - 1].style.display = "block";

  var timeout = slideIntervals[myIndex - 1];
  setTimeout(carousel, timeout);
}

carousel();


var myIndex2 = 0;
carousel2();

function carousel2() {
  var i2;
  var x2 = document.getElementsByClassName("myTexts");
  for (i2 = 0; i2 < x2.length; i2++) {
    x2[i2].style.display = "none";
  }
  myIndex2++;
  if (myIndex2 > x2.length) {
    myIndex2 = 1;
  }
  x2[myIndex2 - 1].style.display = "block";
  setTimeout(carousel2, 25000);
}


document.addEventListener("DOMContentLoaded", function () {

  // --- DOM Cache ---
  // All elements are queried once at page load. Their values are set by Jinja2
  // on the server and do not change until the page reloads at midnight.
  const elClock    = document.getElementById('clock');
  const elDate     = document.getElementById('date');
  const elJumuah   = document.getElementById('jumuah');
  const elCountdownTime  = document.getElementById('countdown-time');
  const elCountdownLabel = document.getElementById('countdown-label');
  const elFajrc    = document.getElementById('fajrc');
  const elMysunc   = document.getElementById('mysunc');
  const elDhuhrc   = document.getElementById('dhuhrc');
  const elAsrc     = document.getElementById('asrc');
  const elMaghribc = document.getElementById('maghribc');
  const elIshac    = document.getElementById('ishac');
  const elFajrt    = document.getElementById('fajrt');

  // --- Blackout overlay DOM refs ---
  const elBlackoutOverlay = document.getElementById('blackout-overlay');
  const elBlackoutClock   = document.getElementById('blackout-clock');
  const elBlackoutDate    = document.getElementById('blackout-date');
  const elBlackoutMsg     = document.getElementById('blackout-message');

  // --- Blackout overlay DOM relocation ---
  // Guarantees the overlay is a direct child of <body>, escaping any <center>
  // tags or mis-parsed containers from the legacy HTML structure. appendChild
  // moves an already-attached node — it does not clone it. The guard makes
  // this a no-op on displays where the overlay is already correctly placed.
  if (elBlackoutOverlay && elBlackoutOverlay.parentNode !== document.body) {
    document.body.appendChild(elBlackoutOverlay);
  }


  // --- Prayer Timestamp Cache ---
  // Parsed once at page load. The hidden element values are Jinja2-rendered
  // timestamps that are constant for the day; re-parsing them every second
  // would be wasteful. The final entry (tomorrow's Fajr) acts as the
  // post-Isha fallback so the countdown is always pointing at something valid.
  const prayers = [
    { name: 'Fajr Salah',      time: new Date(elFajrc.innerHTML).getTime()    },
    { name: 'Sunrise',          time: new Date(elMysunc.innerHTML).getTime()   },
    { name: elJumuah.innerHTML, time: new Date(elDhuhrc.innerHTML).getTime()   },
    { name: 'Asr Salah',       time: new Date(elAsrc.innerHTML).getTime()     },
    { name: 'Maghrib Salah',   time: new Date(elMaghribc.innerHTML).getTime() },
    { name: 'Isha Salah',      time: new Date(elIshac.innerHTML).getTime()    },
    { name: 'Fajr Salah',      time: new Date(elFajrt.innerHTML).getTime()    },
  ];

  // --- Jama'ah Blackout Timestamp Cache ---
  // Separate from `prayers` — contains only the 5 actual salah Jama'at times.
  // Sunrise and tomorrow's Fajr are intentionally excluded: Sunrise is not a
  // congregational prayer, and tomorrow's Fajr must never trigger today's blackout.
  // elJumuah.innerHTML resolves to "Jumu'ah" on Fridays, "Dhuhr" otherwise.
  const jamaatPrayers = [
    { name: 'Fajr Salah',            time: new Date(elFajrc.innerHTML).getTime()    },
    { name: elJumuah.innerHTML,       time: new Date(elDhuhrc.innerHTML).getTime()   },
    { name: 'Asr Salah',             time: new Date(elAsrc.innerHTML).getTime()     },
    { name: 'Maghrib Salah',         time: new Date(elMaghribc.innerHTML).getTime() },
    { name: 'Isha Salah',            time: new Date(elIshac.innerHTML).getTime()    },
  ];


  //MASJID CLOCK
  setInterval(function masjidClock() {
    //CURRENT TIME (12H)

    let now = new Date();
    let nowMs = now.getTime();

    let hour = now.getHours();
    let min = now.getMinutes();
    let sec = now.getSeconds();
    am_pm = "am";

    if (hour > 12) {
      hour -= 12;
      am_pm = "pm";
    }
    if (hour == 0) {
      hour = 12;
      am_pm = "am";
    }
    if (hour == 12) {
      am_pm = "pm";
    }

    min = min < 10 ? "0" + min : min;
    sec = sec < 10 ? "0" + sec : sec;

    elClock.innerHTML = hour + ":" + min + ":" + sec + " " + am_pm;

    //CURRENT HIJRI + GREGORIAN DATE

    $(function () {
      $(".hijri").hijriDate({
        weekDayLang: "en",
        hijriLang: "en",
        gregLang: "en",
        correction: 1,
      });
    });

    const nth = function (da) {
      if (da > 3 && da < 21) return "th";
      switch (da % 10) {
        case 1:  return "st";
        case 2:  return "nd";
        case 3:  return "rd";
        default: return "th";
      }
    };

    date = now.getDate();
    month = [
      "January", "February", "March",     "April",
      "May",     "June",     "July",      "August",
      "September","October", "November",  "December",
    ][now.getMonth()];

    elDate.innerHTML = date + nth(date) + " " + month + " " + now.getFullYear();

    // --- BLACKOUT CHECK ---
    // Placed here so elClock.innerHTML and elDate.innerHTML are already written
    // and can be mirrored accurately into the overlay every tick.
    // Short-circuits immediately if BLACKOUT_ENABLED is false; the !== false
    // pattern also treats undefined (variable absent) as enabled, preventing
    // a silent failure from breaking the feature unexpectedly.
    const BLACKOUT_MS  = (window.BLACKOUT_DURATION || 15) * 60000;
    const activePrayer = (window.BLACKOUT_ENABLED !== false)
      ? jamaatPrayers.find(p => nowMs >= p.time && nowMs < p.time + BLACKOUT_MS)
      : null;
    if (elBlackoutOverlay) {
      if (activePrayer) {
        elBlackoutOverlay.style.display = 'flex';
        if (elBlackoutMsg)   elBlackoutMsg.innerHTML   = activePrayer.name + ' in progress\u2026';
        if (elBlackoutClock) elBlackoutClock.innerHTML = elClock.innerHTML;
        if (elBlackoutDate)  elBlackoutDate.innerHTML  = elDate.innerHTML;
      } else {
        elBlackoutOverlay.style.display = 'none';
      }
    }

    //COUNTDOWN TO NEXT SALAH
    // Walk the pre-built prayers array and find the first entry whose time
    // is still in the future. If all entries are past (shouldn't happen before
    // tomorrow's Fajr is served), fall back to the last entry.

    const next = prayers.find(p => nowMs <= p.time) || prayers[prayers.length - 1];
    const countDownDate = next.time;
    const salah = next.name;

    var distance = countDownDate - nowMs + 1000;

    var hours   = Math.floor(distance / (1000 * 60 * 60));
    var minutes = Math.floor((distance % (1000 * 60 * 60)) / (1000 * 60));
    var seconds = Math.floor((distance % (1000 * 60)) / 1000);

    // p() — pluralise helper. Returns "1 hour" or "2 hours", "1 second" or "3 seconds", etc.
    const p = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

    // Build the countdown string at the most useful granularity:
    //   hours remaining   → show hours & minutes  (seconds not useful at this scale)
    //   minutes remaining → show minutes & seconds
    //   final minute      → show seconds only
    let countdownStr;
    if (hours > 0) {
      countdownStr = `${p(hours,'hour')} & ${p(minutes,'minute')}`;
    } else if (minutes > 0) {
      countdownStr = `${p(minutes,'minute')} & ${p(seconds,'second')}`;
    } else {
      countdownStr = p(seconds, 'second');
    }

    if (elCountdownLabel) elCountdownLabel.innerHTML = salah + ' in ';
    if (elCountdownTime)  elCountdownTime.innerHTML  = countdownStr;

    if (distance < 0 && elCountdownTime) {
      elCountdownTime.innerHTML = 'Madina Masjid & Islamic Centre';
    }

  }, 1000);

  if (elCountdownTime) elCountdownTime.innerHTML = 'Madina Masjid & Islamic Centre';

  //INVISIBLE CURSOR
  document.body.style.cursor = "none";

}); // end DOMContentLoaded


//AUTO REFRESH
// Placed outside DOMContentLoaded — schedules a setTimeout using only
// native Date arithmetic, with no dependency on any DOM element.

function refreshAt(hours, minutes, seconds) {
  var now = new Date();
  var then = new Date();

  if (
    now.getHours() > hours ||
    (now.getHours() == hours && now.getMinutes() > minutes) ||
    (now.getHours() == hours &&
      now.getMinutes() == minutes &&
      now.getSeconds() >= seconds)
  ) {
    then.setDate(now.getDate() + 1);
  }
  then.setHours(hours);
  then.setMinutes(minutes);
  then.setSeconds(seconds);

  var timeout = then.getTime() - now.getTime();
  // DST guard: during the repeated autumn hour (or any clock jump) the target
  // can resolve to the past; a negative timeout would reload instantly in a loop.
  if (timeout <= 0) return;
  setTimeout(function () {
    window.location.reload(true);
  }, timeout);
}

refreshAt(0, 0, 0); //Will refresh the page at 0:00
refreshAt(0, 1, 0); //Will refresh the page at 0:01
refreshAt(1, 56, 0); //Will refresh the page at 1:56
