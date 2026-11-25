
export default function CVTSLoader({ text = "Loading..." }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3">
      <img
        src="/brand/cvts_icon_transparent.svg"
        alt="CVTS"
        className="h-16 w-16 animate-spin motion-reduce:animate-none"
        style={{ animationDuration: "2s" }}
      />

      <p className="text-sm font-semibold tracking-wide text-white">
        {text}
      </p>
    </div>
  );
}
