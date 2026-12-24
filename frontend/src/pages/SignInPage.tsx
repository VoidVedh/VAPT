import type { FormEvent } from 'react';
import { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Input, Label } from '@/components/ui/input';
import { usePageTitle } from '@/components/shared/PageHeader';
import { useAppStore } from '@/state/app-store';

export function SignInPage() {
  usePageTitle('Sign In');

  const navigate = useNavigate();

  const {
    signIn,
    isSignedIn,
    sessionNotice,
  } = useAppStore();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  if (isSignedIn) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();

    if (pending) return;

    setPending(true);
    setError('');

    try {
      await signIn(email, password);
      navigate('/', { replace: true });
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : 'Authentication failed.',
      );
    } finally {
      setPassword('');
      setShowPassword(false);
      setPending(false);
    }
  };

  return (
    <div className="min-h-dvh bg-canvas cyber-grid-bg flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-4xl grid gap-6 lg:grid-cols-5">

        <section className="lg:col-span-2 rounded-2xl border border-border-subtle bg-card p-6 shadow-sm flex flex-col justify-between">
          <div className="space-y-6">
            <div className="flex items-center gap-3">
              <img
                src="/vapt-logo.png"
                alt="VAPT Platform"
                width={48}
                height={48}
              />
              <div>
                <p className="text-lg font-bold text-ink-primary">
                  VAPT Platform
                </p>
                <p className="text-xs text-ink-secondary">
                  Application Security Workspace
                </p>
              </div>
            </div>

            <h1 className="text-2xl font-bold text-ink-primary">
              Authorized Security Operations Portal
            </h1>

            <p className="text-sm text-ink-secondary">
              Sign in with your authorized company account.
            </p>
          </div>

          <div className="mt-8 border-t border-border-subtle pt-4 flex items-center gap-2 text-xs text-ink-secondary">
            <ShieldCheck className="h-4 w-4 text-emerald-500" />
            Server-enforced access controls
          </div>
        </section>

        <Card className="lg:col-span-3 rounded-2xl">
          <CardHeader>
            <CardTitle>Sign in</CardTitle>
            <CardDescription>
              Use your registered email and password.
            </CardDescription>
          </CardHeader>

          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-5">

              <div className="space-y-2">
                <Label htmlFor="signin-email">
                  Work email
                </Label>

                <Input
                  id="signin-email"
                  type="email"
                  autoComplete="username"
                  required
                  disabled={pending}
                  value={email}
                  onChange={(event) =>
                    setEmail(event.target.value)
                  }
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="signin-password">
                  Password
                </Label>

                <div className="relative">
                  <Input
                    id="signin-password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    required
                    maxLength={128}
                    disabled={pending}
                    value={password}
                    className="pr-11"
                    onChange={(event) =>
                      setPassword(event.target.value)
                    }
                  />

                  <button
                    type="button"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    aria-pressed={showPassword}
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-ink-secondary"
                  >
                    {showPassword
                      ? <EyeOff className="h-4 w-4" />
                      : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {(error || sessionNotice) && (
                <p role="alert" className="text-sm text-rose-500">
                  {error || sessionNotice}
                </p>
              )}

              <Button
                type="submit"
                size="lg"
                disabled={pending}
                className="w-full"
              >
                {pending ? 'Signing in...' : 'Sign in'}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
