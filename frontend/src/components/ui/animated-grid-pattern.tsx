"use client";

import React, { useEffect, useId, useState } from "react";

interface AnimatedGridPatternProps {
  width?: number;
  height?: number;
  numSquares?: number;
  maxOpacity?: number;
  className?: string;
}

interface SquareItem {
  id: number;
  x: number;
  y: number;
  delay: number;
  duration: number;
}

export function AnimatedGridPattern({
  width = 48,
  height = 48,
  numSquares = 24,
  maxOpacity = 0.16,
  className = "",
}: AnimatedGridPatternProps) {
  const patternId = useId();
  const [squares, setSquares] = useState<SquareItem[]>([]);

  useEffect(() => {
    const generated: SquareItem[] = Array.from({ length: numSquares }, (_, i) => ({
      id: i,
      x: Math.floor(Math.random() * 26),
      y: Math.floor(Math.random() * 18),
      delay: Number(((i % 7) * 0.6).toFixed(1)),
      duration: 3.5 + (i % 4),
    }));
    setSquares(generated);
  }, [numSquares]);

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`}
    >
      <svg
        className="h-full w-full stroke-neutral-200/75 [mask-image:radial-gradient(ellipse_at_center,white_35%,transparent_80%)]"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <pattern
            id={patternId}
            width={width}
            height={height}
            patternUnits="userSpaceOnUse"
          >
            <path
              d={`M.5 ${height}V.5H${width}`}
              fill="none"
              strokeDasharray="0"
            />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill={`url(#${patternId})`} />
        <g>
          {squares.map((sq) => (
            <rect
              key={sq.id}
              width={width - 1}
              height={height - 1}
              x={sq.x * width + 0.5}
              y={sq.y * height + 0.5}
              fill="#8c5832"
              strokeWidth="0"
              opacity={0}
            >
              <animate
                attributeName="opacity"
                values={`0;${maxOpacity};0`}
                dur={`${sq.duration}s`}
                begin={`${sq.delay}s`}
                repeatCount="indefinite"
              />
            </rect>
          ))}
        </g>
      </svg>
    </div>
  );
}
