import { useState, useEffect } from "react";

export default function CountUp({ end, suffix, duration }) {

  const [n, setN] = useState(0);

  useEffect(() => {

    let start = 0;

    const step = end / (duration / 16);

    const timer = setInterval(() => {

      start += step;

      if (start >= end) { setN(end); clearInterval(timer); }

      else { setN(Math.floor(start)); }

    }, 16);

    return () => clearInterval(timer);

  }, [end, duration]);

  return <span>{n}{suffix}</span>;

}



/* ?━ 3D Showcase Card ?━ */

