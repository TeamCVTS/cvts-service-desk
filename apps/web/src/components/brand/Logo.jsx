export default function Logo({ size = 40, variant = "full" }) {
  const isFull = variant === "full";

  return (
    <img
      src={isFull ? "/brand/cvts_banner.svg" : "/brand/cvts_icon_transparent.svg"}
      alt="CVTS"
      style={{
        height: size,
        width: "auto",
        objectFit: "contain",
      }}
    />
  );
}