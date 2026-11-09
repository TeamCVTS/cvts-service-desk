import { AuthProvider } from "./state/useAuth";
import AppRouter from "./router";

export default function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}
