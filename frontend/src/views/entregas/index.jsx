import { useCallback, useEffect, useState } from 'react';
import { Alert, Box, Button, Chip, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, InputAdornment, Paper, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography } from '@mui/material';
import { Search as SearchIcon, Refresh as RefreshIcon, LocalShippingOutlined, Schedule, CheckCircleOutline, Inventory2Outlined, History, SaveOutlined } from '@mui/icons-material';
import useStudio from '../../hooks/useStudio';
import { fetchReservas } from '../../api/reservasService';
import { fetchEntregas, createEntrega, updateEntrega, fetchHistorialEntrega } from '../../api/galeriasService';

const C = { primary: '#68745B', hover: '#59634B', text: '#343B32', muted: '#72796D', border: '#E2E5DD', soft: '#E9EDE4' };
const estados = ['Pendiente', 'En proceso', 'Lista', 'Entregada'];
const colores = { Pendiente: ['#F5EDE0', '#8A6536'], 'En proceso': ['#E6EDF5', '#405D7B'], Lista: ['#E9EDE4', '#59634B'], Entregada: ['#E8F0E2', '#3B5C30'] };
const vacio = { id_reservacion: '', fecha_compromiso: '', domicilio: '' };
const panel = { p: { xs: 2, md: 3 }, bgcolor: '#fff', border: `1px solid ${C.border}`, borderRadius: 3 };
const titulo = { fontFamily: 'Georgia, serif', color: C.text };
const boton = { bgcolor: C.primary, color: '#fff', textTransform: 'none', borderRadius: 2, fontWeight: 600, '&:hover': { bgcolor: C.hover } };
const secundario = { color: C.primary, borderColor: '#AAB8A1', textTransform: 'none', borderRadius: 2, '&:hover': { bgcolor: C.soft, borderColor: C.primary } };
const campoSx = { '& .MuiOutlinedInput-root': { borderRadius: '12px', bgcolor: '#fff', '& fieldset': { borderColor: '#DCE2D8' }, '&.Mui-focused fieldset': { borderColor: '#254C41' } } };
const fecha = v => v ? String(v).slice(0, 10).split('-').reverse().join('/') : 'Sin fecha';

function Resumen({ titulo, valor, icono }) {
  return <Paper elevation={0} sx={{ ...panel, borderRadius: '26px', minWidth: 0 }}><Stack direction="row" justifyContent="space-between" spacing={1}><Box><Typography variant="body2" color={C.muted}>{titulo}</Typography><Typography sx={{ fontFamily: 'Georgia, serif', fontSize: '2.25rem', fontWeight: 600, color: '#254C41', lineHeight: 1.2 }}>{valor}</Typography></Box><Box sx={{ width: 48, height: 48, borderRadius: '17px', bgcolor: C.soft, color: C.primary, display: 'grid', placeItems: 'center', flexShrink: 0 }}>{icono}</Box></Stack></Paper>;
}

export default function EntregasView() {
  const { accessKey } = useStudio();
  const [items, setItems] = useState([]), [reservas, setReservas] = useState([]);
  const [form, setForm] = useState(vacio), [seleccion, setSeleccion] = useState({});
  const [historial, setHistorial] = useState(null), [error, setError] = useState('');
  const [busy, setBusy] = useState(true), [exito, setExito] = useState('');
  const [busqueda, setBusqueda] = useState(''), [filtro, setFiltro] = useState('Todas');
  const cargar = useCallback(async () => {
    const [e, r] = await Promise.all([fetchEntregas(accessKey), fetchReservas(accessKey)]);
    setItems(e); setReservas(r);
  }, [accessKey]);
  useEffect(() => { setBusy(true); setError(''); cargar().catch(e => setError(e.message)).finally(() => setBusy(false)); }, [cargar]);
  const ejecutar = async (fn, mensaje = '', recargar = true) => {
    setBusy(true); setError(''); setExito('');
    try { await fn(); if (recargar) await cargar(); setExito(mensaje); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const campo = k => ({ value: form[k], onChange: e => setForm(prev => ({ ...prev, [k]: e.target.value })) });
  const reservaDe = i => reservas.find(r => String(r.id) === String(i.id_reservacion));
  const cliente = i => reservaDe(i)?.client_name || 'Cliente no disponible';
  const disponibles = reservas.filter(r => r.status === 'Confirmada' && !items.some(i => String(i.id_reservacion) === String(r.id)));
  const filtradas = items.filter(i => (filtro === 'Todas' || i.estado === filtro) && [i.id_entrega, i.id_reservacion, cliente(i), i.domicilio].join(' ').toLowerCase().includes(busqueda.trim().toLowerCase()));
  return <Box sx={{ py: 1 }}>
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, minmax(0, 1fr))', lg: 'repeat(4, minmax(0, 1fr))' }, gap: 2, mb: 3 }}>
      {estados.map((s, n) => <Resumen key={s} titulo={s === 'Lista' ? 'Listas para entregar' : s === 'Entregada' ? 'Entregadas' : s === 'Pendiente' ? 'Pendientes' : s} valor={items.filter(i => i.estado === s).length} icono={[<Schedule />, <LocalShippingOutlined />, <Inventory2Outlined />, <CheckCircleOutline />][n]} />)}
    </Box>
    {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
    {exito && <Alert severity="success" sx={{ mb: 2 }}>{exito}</Alert>}
    <Paper elevation={0} sx={{ ...panel, mb: 3 }}>
      <Typography variant="h5" sx={titulo}>Nueva entrega</Typography>
      <Typography variant="body2" color={C.muted} sx={{ mt: .5, mb: 2.5 }}>Registra el compromiso de entrega de una reservación confirmada.</Typography>
      <Box component="form" onSubmit={e => { e.preventDefault(); ejecutar(async () => { await createEntrega({ ...form, id_reservacion: Number(form.id_reservacion) }, accessKey); setForm(vacio); }, 'Entrega registrada correctamente.'); }}>
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '2fr 1fr 2fr' }, gap: 2 }}>
          <TextField select label="Reservación" required disabled={busy} {...campo('id_reservacion')} slotProps={{ select: { native: true }, inputLabel: { shrink: true } }} sx={campoSx}><option value="">Seleccionar</option>{disponibles.map(r => <option key={r.id} value={r.id}>#{r.id} - {r.client_name}</option>)}</TextField>
          <TextField label="Fecha compromiso" type="date" required disabled={busy} {...campo('fecha_compromiso')} slotProps={{ inputLabel: { shrink: true } }} sx={campoSx} />
          <TextField label="Domicilio de entrega" required disabled={busy} {...campo('domicilio')} slotProps={{ htmlInput: { maxLength: 255 } }} sx={campoSx} />
        </Box>
        <Stack direction="row" justifyContent="flex-end" sx={{ mt: 2 }}><Button type="submit" variant="contained" disabled={busy || !disponibles.length} sx={boton}>Registrar entrega</Button></Stack>
      </Box>
    </Paper>
    <Paper elevation={0} sx={panel}>
      <Stack direction={{ xs: 'column', md: 'row' }} justifyContent="space-between" alignItems={{ xs: 'stretch', md: 'center' }} spacing={2} sx={{ mb: 3 }}><Box><Typography variant="h5" sx={titulo}>Entregas registradas</Typography><Typography variant="body2" color={C.muted}>{filtradas.length} de {items.length} entregas</Typography></Box><Button variant="outlined" sx={secundario} disabled={busy} startIcon={busy ? <CircularProgress size={16} /> : <RefreshIcon />} onClick={() => ejecutar(async () => { })}>Actualizar</Button></Stack>
      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ mb: 3 }}><TextField fullWidth size="small" placeholder="Buscar por cliente, reservación o domicilio..." value={busqueda} onChange={e => setBusqueda(e.target.value)} sx={campoSx} slotProps={{ htmlInput: { 'aria-label': 'Buscar entregas' }, input: { startAdornment: <InputAdornment position="start"><SearchIcon sx={{ color: C.muted }} /></InputAdornment> } }} /><TextField select size="small" value={filtro} onChange={e => setFiltro(e.target.value)} slotProps={{ select: { native: true }, htmlInput: { 'aria-label': 'Filtrar entregas' } }} sx={{ ...campoSx, minWidth: 210 }}><option value="Todas">Todos los estados</option>{estados.map(s => <option key={s}>{s}</option>)}</TextField></Stack>
      <TableContainer sx={{ border: `1px solid ${C.border}`, borderRadius: 2 }}><Table sx={{ minWidth: 850 }}><TableHead sx={{ bgcolor: '#F6F7F3' }}><TableRow>{['Reservación / cliente', 'Fecha compromiso', 'Domicilio', 'Estado actual', 'Acciones'].map(t => <TableCell key={t} sx={{ fontWeight: 700, color: C.text }}>{t}</TableCell>)}</TableRow></TableHead><TableBody>
        {filtradas.map(i => { const color = colores[i.estado] || colores.Pendiente; return <TableRow hover key={i.id_entrega} data-testid={`entrega-${i.id_entrega}`}><TableCell><Typography fontWeight={600}>#{i.id_reservacion}</Typography><Typography variant="body2" color={C.muted}>{cliente(i)}</Typography></TableCell><TableCell>{fecha(i.fecha_compromiso)}</TableCell><TableCell sx={{ maxWidth: 220, overflowWrap: 'anywhere' }}>{i.domicilio || '—'}</TableCell><TableCell data-testid="estado-actual"><Chip size="small" label={i.estado} sx={{ bgcolor: color[0], color: color[1], fontWeight: 700, borderRadius: 2 }} /></TableCell><TableCell><Stack spacing={1}><TextField select size="small" label="Estado" disabled={busy} value={seleccion[i.id_entrega] || i.estado} onChange={e => setSeleccion(prev => ({ ...prev, [i.id_entrega]: e.target.value }))} slotProps={{ select: { native: true }, inputLabel: { shrink: true } }} sx={campoSx}>{estados.map(s => <option key={s}>{s}</option>)}</TextField><Stack direction="row" spacing={1}><Button size="small" variant="contained" startIcon={<SaveOutlined />} disabled={busy} sx={boton} onClick={() => ejecutar(() => updateEntrega(i.id_entrega, { estado: seleccion[i.id_entrega] || i.estado }, accessKey), 'Estado actualizado correctamente.')}>Guardar estado</Button><Button size="small" variant="outlined" startIcon={<History />} disabled={busy} sx={secundario} onClick={() => ejecutar(async () => setHistorial({ id: i.id_entrega, eventos: await fetchHistorialEntrega(i.id_entrega, accessKey) }), '', false)}>Historial</Button></Stack></Stack></TableCell></TableRow>; })}
        {!filtradas.length && <TableRow><TableCell colSpan={5} align="center" sx={{ py: 5, color: C.muted }}>{busy ? 'Cargando entregas...' : 'No se encontraron entregas.'}</TableCell></TableRow>}
      </TableBody></Table></TableContainer>
    </Paper>
    <Dialog open={historial !== null} onClose={() => setHistorial(null)} fullWidth maxWidth="sm" PaperProps={{ sx: { borderRadius: 3 } }}><DialogTitle sx={titulo}>Historial de entrega {historial ? `#${historial.id}` : ''}</DialogTitle><DialogContent dividers><Stack spacing={2}>{historial?.eventos.map((h, n) => <Box key={n} sx={{ border: `1px solid ${C.border}`, borderRadius: 2, p: 2 }}><Typography fontWeight={700} color={C.text}>{h.estado_nuevo}</Typography>{h.comentario && <Typography variant="body2" color={C.muted}>{h.comentario}</Typography>}</Box>)}{historial?.eventos.length === 0 && <Typography color={C.muted}>No hay cambios registrados.</Typography>}</Stack></DialogContent><DialogActions><Button sx={secundario} onClick={() => setHistorial(null)}>Cerrar historial</Button></DialogActions></Dialog>
  </Box>;
}
