export function Court() {
  return (
    <svg className="court" viewBox="0 0 430 145" aria-hidden="true">
      <defs>
        <linearGradient id="sun" x1="0" x2="0" y1="0" y2="1">
          <stop stopColor="#eccb8a" />
          <stop offset="1" stopColor="#eccb8a" stopOpacity=".23" />
        </linearGradient>
        <g id="tree">
          <path
            d="M-18 0Q-38-7-24-27Q-24-36-15-36Q-7-56 7-45Q22-47 22-31Q37-26 28-9Q23 2 5 1Z"
            fill="var(--leaf)"
            stroke="none"
          />
          <path
            d="M2 8L0-34M0-23L-9-32M1-10L-15-23M1-3L18-22M0-18L11-31"
            strokeWidth="1.4"
          />
        </g>
        <g id="wing">
          <path d="M0 0v-39l80-10v49Z" fill="var(--paper)" />
          <path d="M-3-39l83-11v5L-3-35Z" fill="#d4a664" />
          {Array.from({ length: 8 }, (_, i) => (
            <path
              key={i}
              d={
                "M" + (5 + i * 10) + " -4v-" + (26 + i) + "h4v" + (26 + i) + "Z"
              }
              fill="var(--leaf)"
            />
          ))}
          <path d="M-3-4L80-4M-3 0h84M0-13l80-3" />
        </g>
      </defs>
      <circle cx="215" cy="82" r="73" fill="url(#sun)" />
      <g
        stroke="var(--art)"
        strokeWidth="1.25"
        fill="none"
        strokeLinejoin="round"
        strokeLinecap="round"
      >
        <g opacity=".58">
          <path d="M27 69h82M58 63h76M318 52h57M340 47h53M102 94H8M324 87h80" />
          <path d="M91 42q7-1 11 5 2-7 11-8m11-7q6 0 9 4 2-5 8-6m154 3q5 0 8 5 2-5 8-6m-1 31q7-1 10 4 4-6 10-7" />
        </g>
        <use href="#tree" transform="translate(76 122) scale(.82)" />
        <use href="#tree" transform="translate(357 118) scale(1.02)" />
        <use href="#wing" transform="translate(85 127)" />
        <use href="#wing" transform="translate(345 127) scale(-1 1)" />
        <path
          fill="var(--paper)"
          d="M157 125V74h116v51zM179 69V56a36 33 0 0 1 72 0v13z"
        />
        <path
          d="M185 55c0-15 13-31 30-32-10 2-18 19-18 32m48 0c0-15-13-31-30-32 10 2 18 19 18 32M215 23v-13m-6 12v-4h12v4"
          opacity=".72"
        />
        <path
          d="M175 55h80v5h-80zM153 70h124v6H153zM152 121h126v5H152z"
          fill="#daa966"
        />
        <path
          d="M168 66h94v4h-94zM176 60h78v6h-78zM153 80h124M149 126h132v4H149zM145 130h140v4H145z"
          fill="var(--paper)"
        />
        {Array.from({ length: 12 }, (_, i) => (
          <path key={i} d={"M" + (181 + i * 6) + " 62v2"} />
        ))}
        {[163, 175, 187, 199, 227, 239, 251, 263].map((x) => (
          <path
            key={x}
            d={"M" + x + " 80v38h4V80M" + (x - 1) + " 118h6v3h-6Z"}
            fill="var(--leaf)"
          />
        ))}
        <path d="M209 120V96a6 6 0 1 1 12 0v24Z" fill="var(--art)" />
        <circle cx="215" cy="84" r="2" />
        <use href="#tree" transform="translate(48 123) scale(.71)" />
        <use href="#tree" transform="translate(385 125) scale(.61)" />
        <path
          d="M18 131h127m140 0h128M6 134h67m289 0h60M87 135h52m150 0h36M122 139h186"
          opacity=".67"
        />
      </g>
    </svg>
  );
}
