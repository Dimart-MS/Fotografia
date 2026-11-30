import { useState } from 'react';
import CloseIcon from '@mui/icons-material/Close';
import BadgeOutlinedIcon from '@mui/icons-material/BadgeOutlined';
import PersonOutlineIcon from '@mui/icons-material/PersonOutline';
import EmailOutlinedIcon from '@mui/icons-material/EmailOutlined';
import PhoneOutlinedIcon from '@mui/icons-material/PhoneOutlined';
import PlaceOutlinedIcon from '@mui/icons-material/PlaceOutlined';
import {
  Avatar,
  Box,
  Button,
  Chip,
  Dialog,
  DialogContent,
  DialogTitle,
  Divider,
  IconButton,
  InputAdornment,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
  Alert,
  CircularProgress,
  DialogActions,
} from '@mui/material';

import EmptyState from '../../ui-component/EmptyState';
import Icon from '../../ui-component/Icon';

import {
  getClientInitials,
  getLocalToday
} from '../../utils/formatters';

import useStudio from '../../hooks/useStudio';

import {
  habilitarAccesoCliente,
  restablecerContrasenaCliente
} from '../../api/clientesService';

// ==============================|| GESTIÓN DE CLIENTES ||============================== //

export default function ClientesView() {
  const {
    accessKey,
    directoryClients = [],
    directoryLoading,
    directoryError,
    saving,
    search,
    setSearch,
    openClientModal,
    openBookingModal,
    handleUpdateClient,
    handleDeactivateClient,
    handleReactivateClient
  } = useStudio();
  const clients = directoryClients;

  // Alternar entre tarjetas y tabla
  const [viewMode, setViewMode] = useState('cards');

  // Cliente seleccionado para mostrar su perfil
  const [selectedClient, setSelectedClient] = useState(null);

  const [clientStatus, setClientStatus] = useState('activos');
  const [clientAction, setClientAction] = useState(null);
  const [actionClient, setActionClient] = useState(null);
  const [actionError, setActionError] = useState('');
  const [accessAction, setAccessAction] = useState(null);
  const [accessClient, setAccessClient] = useState(null);
  const [accessSaving, setAccessSaving] = useState(false);
  const [accessError, setAccessError] = useState('');
  const [accessSuccess, setAccessSuccess] = useState('');
  const [temporaryPassword, setTemporaryPassword] = useState('');

  const [editForm, setEditForm] = useState({
    name: '',
    email: '',
    phone: '',
    address: ''
  });

  // Búsqueda
  const normalizedQuery = (search || '').trim().toLowerCase();

  const clientsByStatus = clients.filter((client) => {
    if (clientStatus === 'activos') {
      return client.active === true;
    }

    if (clientStatus === 'inactivos') {
      return client.active === false;
    }

    return true;
  });

  const filteredClients = clientsByStatus.filter((client) => {
    const searchableText = [
      client.name,
      client.email,
      client.phone
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();

    return searchableText.includes(normalizedQuery);
  });

  // Indicadores
  const totalClients = clients.length;

  const clientsWithEmail = clients.filter(
    (client) => Boolean(client.email?.trim())
  ).length;

  const clientsWithPhone = clients.filter(
    (client) => Boolean(client.phone?.trim())
  ).length;

  // Crear reservación
  const handleCreateBooking = (client) => {
    openBookingModal(getLocalToday(), client.id);
  };

  // Cambiar tipo de visualización
  const handleViewChange = (_event, newView) => {
    if (newView !== null) {
      setViewMode(newView);
    }
  };

  // Cerrar perfil
  const closeDetails = () => {
    setSelectedClient(null);
  };

  // Crear reservación desde el perfil
  const handleBooking = (clientId) => {
    closeDetails();
    openBookingModal(getLocalToday(), clientId);
  };

  const openEditClient = (client) => {
    setSelectedClient(null);
    setActionClient(client);
    setActionError('');

    setEditForm({
      name: client.name || '',
      email: client.email || '',
      phone: client.phone || '',
      address: client.address || ''
    });

    setClientAction('edit');
  };

  const openStatusConfirmation = (client) => {
    setSelectedClient(null);
    setActionClient(client);
    setActionError('');

    setClientAction(
      client.active ? 'deactivate' : 'activate'
    );
  };

  const closeClientAction = () => {
    if (saving) return;

    setClientAction(null);
    setActionClient(null);
    setActionError('');
  };

  const handleClientAction = async (event) => {
    event.preventDefault();

    if (!actionClient || saving) return;

    setActionError('');

    try {
      if (clientAction === 'edit') {
        await handleUpdateClient(actionClient.id, {
          name: editForm.name.trim(),
          email: editForm.email.trim().toLowerCase(),
          phone: editForm.phone.trim(),
          address: editForm.address.trim()
        });
      } else if (clientAction === 'deactivate') {
        await handleDeactivateClient(actionClient.id);
      } else if (clientAction === 'activate') {
        await handleReactivateClient(actionClient.id);
      } else {
        return;
      }

      setClientAction(null);
      setActionClient(null);
      setActionError('');
    } catch (error) {
      setActionError(
        error.message || 'No se pudo completar la operación.'
      );
    }
  };

  const primaryButtonSx = {
    bgcolor: '#68745B',
    color: '#FFFFFF',
    borderRadius: 2.5,
    minHeight: 42,
    px: 2.5,
    fontWeight: 600,
    textTransform: 'none',
    boxShadow: 'none',
    whiteSpace: 'nowrap',
    '&:hover': {
      bgcolor: '#526047',
      boxShadow: '0 4px 12px rgba(82, 96, 71, 0.18)'
    }
  };

  const secondaryButtonSx = {
    color: '#526047',
    borderColor: '#B7C4AD',
    borderRadius: 2.5,
    minHeight: 42,
    px: 2.5,
    fontWeight: 600,
    textTransform: 'none',
    whiteSpace: 'nowrap',
    '&:hover': {
      borderColor: '#68745B',
      bgcolor: '#F1F4EE'
    }
  };

  const openAccessAction = (client, action) => {
    if (!client.active || saving || accessSaving) {
      return;
    }

    setAccessClient(client);
    setAccessAction(action);
    setAccessError('');
    setAccessSuccess('');
    setTemporaryPassword('');
  };

  const closeAccessAction = () => {
    if (accessSaving) return;

    setAccessAction(null);
    setAccessClient(null);
    setAccessError('');
    setAccessSuccess('');
    setTemporaryPassword('');
  };

  const handleAccessAction = async () => {
    if (
      !accessClient?.id ||
      !accessKey ||
      !accessClient.active ||
      accessSaving ||
      accessSuccess
    ) {
      return;
    }

    setAccessSaving(true);
    setAccessError('');

    try {
      if (accessAction === 'enable') {

        await habilitarAccesoCliente(
          accessClient.id,
          accessKey
        );

        setAccessSuccess(
          'La cuenta de acceso del cliente está habilitada.'
        );

      } else if (accessAction === 'reset') {

        const result = await restablecerContrasenaCliente(
          accessClient.id,
          accessKey
        );

        if (!result.temporary_password) {
          throw new Error(
            'No se recibió la contraseña temporal.'
          );
        }

        setTemporaryPassword(
          result.temporary_password
        );

        setAccessSuccess(
          'La contraseña se restableció correctamente.'
        );
      }

    } catch (error) {

      setAccessError(
        error.message ||
        'No se pudo realizar la operación.'
      );

    } finally {
      setAccessSaving(false);
    }
  };

  return (
    <Box sx={{ pb: 5 }}>
      {/* INDICADORES */}
      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: {
            xs: '1fr',
            sm: 'repeat(3, minmax(0, 1fr))'
          },
          gap: 2,
          mb: 3
        }}
      >
        {[
          {
            title: 'Total de clientes',
            value: totalClients,
            icon: 'people'
          },
          {
            title: 'Con correo registrado',
            value: clientsWithEmail,
            icon: 'check'
          },
          {
            title: 'Con teléfono registrado',
            value: clientsWithPhone,
            icon: 'check'
          }
        ].map((stat) => (
          <Paper
            key={stat.title}
            elevation={0}
            sx={{
              p: 3,
              borderRadius: 3,
              border: '1px solid #E2E5DD',
              bgcolor: '#FFFFFF'
            }}
          >
            <Stack
              direction="row"
              justifyContent="space-between"
              alignItems="flex-start"
            >
              <Box>
                <Typography
                  variant="body2"
                  sx={{ color: '#72796D' }}
                >
                  {stat.title}
                </Typography>

                <Typography
                  variant="h3"
                  sx={{
                    fontWeight: 700,
                    color: '#354337',
                    mt: 1
                  }}
                >
                  {stat.value}
                </Typography>
              </Box>

              <Box
                sx={{
                  width: 44,
                  height: 44,
                  borderRadius: 2,
                  bgcolor: '#E9EDE4',
                  color: '#68745B',
                  display: 'grid',
                  placeItems: 'center'
                }}
              >
                <Icon name={stat.icon} size={22} />
              </Box>
            </Stack>
          </Paper>
        ))}
      </Box>

      {/* DIRECTORIO */}
      <Paper
        elevation={0}
        sx={{
          p: { xs: 2, md: 3 },
          borderRadius: 3,
          border: '1px solid #E2E5DD'
        }}
      >
        {/* BÚSQUEDA Y VISTAS */}
        <Stack
          direction={{ xs: 'column', md: 'row' }}
          justifyContent="space-between"
          alignItems={{ xs: 'stretch', md: 'center' }}
          spacing={2}
          sx={{ mb: 3 }}
        >
          <Box>
            <Typography
              variant="h5"
              sx={{
                fontFamily: 'Georgia, serif',
                color: '#343B32'
              }}
            >
              Clientes registrados
            </Typography>

            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ mt: 0.5 }}
            >
              {totalClients} clientes registrados
            </Typography>
          </Box>

          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1.5}
            alignItems={{ xs: 'stretch', sm: 'center' }}
          >
            <Box
              sx={{
                display: 'flex',
                alignItems: 'center',
                width: { xs: '100%', sm: 300 },
                height: 44,
                px: 1.5,
                gap: 1.5,
                border: '1px solid #DDE5D7',
                borderRadius: '12px',
                bgcolor: '#FFFFFF',
                boxSizing: 'border-box',
                transition: 'border-color 0.2s',
                '&:hover': {
                  borderColor: '#9AAA8D'
                },
                '&:focus-within': {
                  borderColor: '#68745B'
                }
              }}
            >
              <Box
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  color: '#68745B',
                  flexShrink: 0
                }}
              >
                <Icon name="search" size={18} />
              </Box>

              <Box
                component="input"
                id="buscador-clientes"
                type="search"
                aria-label="Buscar clientes"
                placeholder="Buscar cliente..."
                value={search || ''}
                onChange={(event) => setSearch(event.target.value)}
                sx={{
                  flex: 1,
                  minWidth: 0,
                  width: '100%',
                  border: '0 !important',
                  outline: '0 !important',
                  boxShadow: 'none !important',
                  WebkitAppearance: 'none',
                  appearance: 'none',
                  bgcolor: 'transparent',
                  color: '#343B32',
                  fontSize: '14px',
                  fontFamily: 'inherit',
                  '&:focus, &:focus-visible, &:active': {
                    border: '0 !important',
                    outline: '0 !important',
                    boxShadow: 'none !important'
                  },
                  '&::placeholder': {
                    color: '#92998E',
                    opacity: 1
                  }
                }}
              />

              {search && (
                <IconButton
                  size="small"
                  aria-label="Limpiar búsqueda"
                  onClick={() => setSearch('')}
                  sx={{
                    color: '#68745B',
                    p: 0.3
                  }}
                >
                  <CloseIcon fontSize="small" />
                </IconButton>
              )}
            </Box>

            <Button
              variant="contained"
              onClick={openClientModal}
              sx={{
                bgcolor: '#68745B',
                '&:hover': {
                  bgcolor: '#59634B'
                }
              }}
            >
              Registrar cliente
            </Button>

            <ToggleButtonGroup
              value={viewMode}
              exclusive
              size="small"
              onChange={handleViewChange}
              aria-label="Tipo de visualización"
              sx={{
                alignSelf: { xs: 'stretch', sm: 'center' },
                bgcolor: '#F1F4EE',
                borderRadius: 2.5,
                p: 0.4,
                gap: 0.5,
                '& .MuiToggleButtonGroup-grouped': {
                  border: 0,
                  borderRadius: '8px !important',
                  px: 2,
                  py: 0.9,
                  color: '#68745B',
                  textTransform: 'none',
                  fontWeight: 600,
                  '&.Mui-selected': {
                    bgcolor: '#FFFFFF',
                    color: '#354337',
                    boxShadow: '0 2px 6px rgba(0,0,0,0.08)',
                    '&:hover': {
                      bgcolor: '#FFFFFF'
                    }
                  }
                }
              }}
            >
              <ToggleButton value="cards" aria-label="Vista de tarjetas">
                Tarjetas
              </ToggleButton>

              <ToggleButton value="table" aria-label="Vista de tabla">
                Tabla
              </ToggleButton>
            </ToggleButtonGroup>
          </Stack>
        </Stack>

        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          alignItems={{ xs: 'stretch', sm: 'center' }}
          spacing={2}
          sx={{ mb: 3 }}
        >
          <ToggleButtonGroup
            exclusive
            size="small"
            value={clientStatus}
            aria-label="Estado de clientes"
            onChange={(_event, value) => {
              if (value !== null) {
                setClientStatus(value);
              }
            }}
            sx={{
              bgcolor: '#F1F4EE',
              borderRadius: 2,
              '& .MuiToggleButton-root': {
                textTransform: 'none',
                color: '#526047',
                px: 2
              }
            }}
          >
            <ToggleButton value="activos">
              Activos
            </ToggleButton>

            <ToggleButton value="inactivos">
              Inactivos
            </ToggleButton>

            <ToggleButton value="todos">
              Todos
            </ToggleButton>
          </ToggleButtonGroup>

          <Typography variant="body2" color="text.secondary">
            {filteredClients.length} de {clientsByStatus.length} clientes
          </Typography>
        </Stack>

        {directoryError && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {directoryError}
          </Alert>
        )}

        {directoryLoading && (
          <Stack alignItems="center" sx={{ py: 3 }}>
            <CircularProgress size={28} />
            <Typography variant="body2" sx={{ mt: 1 }}>
              Actualizando directorio...
            </Typography>
          </Stack>
        )}

        {/* SIN CLIENTES */}
        {totalClients === 0 ? (
          <EmptyState
            icon="people"
            iconSize={36}
            title="Sin clientes registrados"
            description="Todavía no hay clientes registrados. Utiliza el botón Registrar cliente para comenzar."
            actionLabel="Registrar cliente"
            onAction={openClientModal}
          />
        ) : filteredClients.length === 0 ? (
          <Box sx={{ py: 3 }}>
            <EmptyState
              icon="search"
              title="No encontramos coincidencias"
              description="Intenta buscar con otro nombre, correo o teléfono."
            />

            <Box sx={{ textAlign: 'center', mt: 2 }}>
              <Button
                onClick={() => setSearch('')}
                sx={{ color: '#526047' }}
              >
                Limpiar búsqueda
              </Button>
            </Box>
          </Box>
        ) : viewMode === 'cards' ? (

          /* VISTA DE TARJETAS */
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: {
                xs: '1fr',
                sm: 'repeat(2, minmax(0, 1fr))',
                xl: 'repeat(3, minmax(0, 1fr))'
              },
              gap: 2.5
            }}
          >
            {filteredClients.map((client) => (
              <Paper
                key={client.id}
                elevation={0}
                sx={{
                  p: 2.5,
                  borderRadius: 3,
                  border: '1px solid #E2E5DD',
                  bgcolor: '#FFFFFF',
                  display: 'flex',
                  flexDirection: 'column',
                  minWidth: 0,
                  transition: '0.2s',
                  '&:hover': {
                    borderColor: '#AAB8A1',
                    boxShadow: '0 6px 20px rgba(0,0,0,0.05)'
                  }
                }}
              >
                <Stack
                  direction="row"
                  alignItems="center"
                  spacing={2}
                  sx={{ mb: 1.5 }}
                >
                  <Avatar
                    sx={{
                      bgcolor: '#E9EDE4',
                      color: '#526047',
                      width: 54,
                      height: 54,
                      fontWeight: 700
                    }}
                  >
                    {getClientInitials(client.name || 'Cliente')}
                  </Avatar>

                  <Box sx={{ minWidth: 0 }}>
                    <Typography
                      variant="h6"
                      sx={{
                        fontFamily: 'Georgia, serif',
                        fontWeight: 600,
                        overflowWrap: 'anywhere'
                      }}
                    >
                      {client.name || 'Sin nombre'}
                    </Typography>

                    <Chip
                      label={client.active ? 'Activo' : 'Inactivo'}
                      size="small"
                      sx={{
                        mt: 0.5,
                        bgcolor: client.active ? '#E9EDE4' : '#FCE8E6',
                        color: client.active ? '#526047' : '#A33A32'
                      }}
                    />
                  </Box>
                </Stack>

                <Box sx={{ mb: 1.5 }}>
                  <Typography
                    variant="caption"
                    color="text.secondary"
                  >
                    CORREO ELECTRÓNICO
                  </Typography>

                  <Typography
                    variant="body2"
                    sx={{ overflowWrap: 'anywhere' }}
                  >
                    {client.email || 'No registrado'}
                  </Typography>
                </Box>

                <Box sx={{ mb: 2 }}>
                  <Typography
                    variant="caption"
                    color="text.secondary"
                  >
                    TELÉFONO
                  </Typography>

                  <Typography variant="body2">
                    {client.phone || 'No registrado'}
                  </Typography>
                </Box>

                <Box sx={{ mb: 2 }}>
                  <Typography
                    variant="caption"
                    color="text.secondary"
                  >
                    DIRECCIÓN
                  </Typography>

                  <Typography
                    variant="body2"
                    sx={{ overflowWrap: 'anywhere' }}
                  >
                    {client.address || 'No registrada'}
                  </Typography>
                </Box>

                <Box sx={{ flexGrow: 1 }} />

                <Stack
                  direction="row"
                  spacing={1}
                  sx={{ mt: 1 }}
                >
                  <Button
                    variant="outlined"
                    fullWidth
                    onClick={() => setSelectedClient(client)}
                    sx={{
                      ...secondaryButtonSx,
                      minWidth: 0,
                      minHeight: 38,
                      px: 1,
                      fontSize: 12
                    }}
                  >
                    Ver perfil
                  </Button>

                  <Button
                    variant="contained"
                    fullWidth
                    onClick={() => handleCreateBooking(client)}
                    disabled={!client.active || saving}
                    sx={{
                      minWidth: 0,
                      minHeight: 38,
                      px: 1,
                      fontSize: 12,
                      whiteSpace: 'nowrap',
                      bgcolor: '#254C41',
                      '&:hover': {
                        bgcolor: '#1D3D34'
                      }
                    }}
                  >
                    Reservar evento
                  </Button>
                </Stack>

                <Stack
                  direction="row"
                  spacing={1}
                  sx={{ mt: 1 }}
                >
                  {client.active && (
                    <Button
                      fullWidth
                      variant="outlined"
                      disabled={saving}
                      onClick={() => openEditClient(client)}
                      sx={{
                        ...secondaryButtonSx,
                        fontSize: 12
                      }}
                    >
                      Editar cliente
                    </Button>
                  )}

                  <Button
                    fullWidth
                    variant="outlined"
                    color={client.active ? 'error' : 'success'}
                    disabled={saving}
                    onClick={() => openStatusConfirmation(client)}
                    sx={{
                      borderRadius: 2.5,
                      textTransform: 'none',
                      fontSize: 12
                    }}
                  >
                    {client.active
                      ? 'Inactivar cliente'
                      : 'Reactivar cliente'}
                  </Button>
                </Stack>
                {client.active && (
                  <Stack spacing={1} sx={{ mt: 1 }}>

                    <Button
                      fullWidth
                      variant="outlined"
                      disabled={saving || accessSaving}
                      onClick={() =>
                        openAccessAction(client, 'enable')
                      }
                      sx={{
                        ...secondaryButtonSx,
                        fontSize: 12
                      }}
                    >
                      Habilitar acceso
                    </Button>

                    <Button
                      fullWidth
                      variant="outlined"
                      disabled={saving || accessSaving}
                      onClick={() =>
                        openAccessAction(client, 'reset')
                      }
                      sx={{
                        ...secondaryButtonSx,
                        fontSize: 12
                      }}
                    >
                      Restablecer contraseña
                    </Button>

                  </Stack>
                )}
              </Paper>
            ))}
          </Box>

        ) : (

          /* VISTA DE TABLA */
          <TableContainer
            sx={{
              border: '1px solid #E2E5DD',
              borderRadius: 2
            }}
          >
            <Table sx={{ minWidth: 750 }}>
              <TableHead>
                <TableRow sx={{ bgcolor: '#F1F4EE' }}>
                  <TableCell>Cliente</TableCell>
                  <TableCell>Correo electrónico</TableCell>
                  <TableCell>Teléfono</TableCell>
                  <TableCell>Dirección</TableCell>
                  <TableCell>Estado</TableCell>
                  <TableCell align="right">Acciones</TableCell>
                </TableRow>
              </TableHead>

              <TableBody>
                {filteredClients.map((client) => (
                  <TableRow
                    key={client.id}
                    hover
                    sx={{
                      '&:last-child td': {
                        borderBottom: 0
                      }
                    }}
                  >
                    <TableCell>
                      <Stack
                        direction="row"
                        alignItems="center"
                        spacing={1.5}
                      >
                        <Avatar
                          sx={{
                            bgcolor: '#E9EDE4',
                            color: '#526047',
                            width: 36,
                            height: 36,
                            fontSize: 13
                          }}
                        >
                          {getClientInitials(client.name || 'Cliente')}
                        </Avatar>

                        <Typography
                          variant="body2"
                          fontWeight={600}
                        >
                          {client.name || 'Sin nombre'}
                        </Typography>
                      </Stack>
                    </TableCell>

                    <TableCell>
                      {client.email || 'No registrado'}
                    </TableCell>

                    <TableCell>
                      {client.phone || 'No registrado'}
                    </TableCell>

                    <TableCell>
                      {client.address || 'No registrada'}
                    </TableCell>

                    <TableCell>
                      <Chip
                        size="small"
                        label={client.active ? 'Activo' : 'Inactivo'}
                        color={client.active ? 'success' : 'default'}
                      />
                    </TableCell>

                    <TableCell align="right">
                      <Stack
                        direction="row"
                        useFlexGap
                        flexWrap="wrap"
                        spacing={1}
                        justifyContent="flex-end"
                        sx={{ minWidth: 280 }}
                      >
                        <Button
                          size="small"
                          variant="outlined"
                          onClick={() => setSelectedClient(client)}
                          sx={{
                            color: '#526047',
                            borderColor: '#AAB8A1'
                          }}
                        >
                          Ver perfil
                        </Button>

                        <Button
                          size="small"
                          variant="contained"
                          onClick={() => handleCreateBooking(client)}
                          disabled={!client.active || saving}
                          sx={{
                            bgcolor: '#68745B',
                            '&:hover': {
                              bgcolor: '#59634B'
                            },
                            whiteSpace: 'nowrap'
                          }}
                        >
                          Reservar
                        </Button>

                        {client.active && (
                          <Button
                            size="small"
                            variant="outlined"
                            disabled={saving}
                            onClick={() => openEditClient(client)}
                          >
                            Editar cliente
                          </Button>
                        )}

                        <Button
                          size="small"
                          variant="outlined"
                          color={client.active ? 'error' : 'success'}
                          disabled={saving}
                          onClick={() => openStatusConfirmation(client)}
                        >
                          {client.active
                            ? 'Inactivar cliente'
                            : 'Reactivar cliente'}
                        </Button>
                        {client.active && (
                          <>
                            <Button
                              size="small"
                              variant="outlined"
                              disabled={saving || accessSaving}
                              onClick={() => openAccessAction(client, 'enable')}
                            >
                              Habilitar acceso
                            </Button>
                            <Button
                              size="small"
                              variant="outlined"
                              disabled={saving || accessSaving}
                              onClick={() => openAccessAction(client, 'reset')}
                            >
                              Restablecer contraseña
                            </Button>
                          </>
                        )}
                      </Stack>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        )}
      </Paper>

      {/* VENTANA DE INFORMACIÓN DEL CLIENTE */}
      <Dialog
        open={Boolean(selectedClient)}
        onClose={closeDetails}
        fullWidth
        maxWidth="sm"
        PaperProps={{
          sx: {
            borderRadius: 4,
            bgcolor: '#FFFFFF'
          }
        }}
      >
        {selectedClient && (
          <>
            <DialogTitle
              sx={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                fontFamily: 'Georgia, serif',
                color: '#343B32'
              }}
            >
              Perfil del cliente

              <IconButton
                onClick={closeDetails}
                aria-label="Cerrar perfil"
                sx={{
                  color: '#526047',
                  bgcolor: '#F1F4EE',
                  border: '1px solid #E2E5DD',
                  '&:hover': {
                    bgcolor: '#E2E9DB'
                  }
                }}
              >
                <CloseIcon fontSize="small" />
              </IconButton>
            </DialogTitle>

            <DialogContent
              dividers
              sx={{ px: 3, py: 2.5 }}
            >
              <Stack spacing={2.5}>
                {/* ENCABEZADO DEL PERFIL */}
                <Stack
                  direction="row"
                  spacing={2}
                  alignItems="center"
                >
                  <Box
                    sx={{
                      width: 65,
                      height: 65,
                      borderRadius: '50%',
                      bgcolor: '#EEF0E9',
                      color: '#68745B',
                      display: 'grid',
                      placeItems: 'center',
                      fontSize: 22,
                      fontWeight: 600
                    }}
                  >
                    {getClientInitials(selectedClient.name || 'Cliente')}
                  </Box>

                  <Box>
                    <Typography
                      variant="h5"
                      sx={{
                        fontFamily: 'Georgia, serif',
                        color: '#343B32'
                      }}
                    >
                      {selectedClient.name || 'Sin nombre'}
                    </Typography>

                    <Typography
                      variant="body2"
                      color="text.secondary"
                    >
                      Cliente registrado en Luz & Memoria
                    </Typography>
                  </Box>
                </Stack>

                <Divider />

                {/* DATOS PERSONALES */}
                <Box>
                  <Typography
                    variant="overline"
                    sx={{
                      color: '#7B856D',
                      letterSpacing: 2
                    }}
                  >
                    INFORMACIÓN PERSONAL
                  </Typography>

                  <Box
                    sx={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                      columnGap: 3,
                      rowGap: 3,
                      mt: 2
                    }}
                  >
                    <ClientDetail
                      icon="hash"
                      label="Identificador"
                      value={selectedClient.id}
                    />

                    <ClientDetail
                      icon="user"
                      label="Nombre completo"
                      value={selectedClient.name}
                    />

                    <ClientDetail
                      icon="mail"
                      label="Correo electrónico"
                      value={selectedClient.email}
                    />

                    <ClientDetail
                      icon="phone"
                      label="Teléfono"
                      value={selectedClient.phone}
                    />

                    <Box sx={{ gridColumn: '1 / -1' }}>
                      <ClientDetail
                        icon="map-pin"
                        label="Dirección"
                        value={selectedClient.address}
                      />
                    </Box>
                  </Box>
                </Box>

                <Divider />

                <AlertMessage />

                <Button
                  variant="contained"
                  fullWidth
                  onClick={() => handleBooking(selectedClient.id)}
                  disabled={!selectedClient.active || saving}
                  sx={{
                    bgcolor: '#68745B',
                    '&:hover': {
                      bgcolor: '#59634B'
                    }
                  }}
                >
                  Crear reservación para este cliente
                </Button>
              </Stack>
            </DialogContent>
          </>
        )}
      </Dialog>


      <Dialog
        open={Boolean(clientAction)}
        onClose={closeClientAction}
        fullWidth
        maxWidth="sm"
        PaperProps={{
          sx: {
            borderRadius: 4,
            bgcolor: '#FFFFFF'
          }
        }}
      >
        <Box
          component="form"
          onSubmit={handleClientAction}
        >
          <DialogTitle
            sx={{
              fontFamily: 'Georgia, serif',
              color: '#343B32'
            }}
          >
            {clientAction === 'edit'
              ? 'Editar cliente'
              : clientAction === 'deactivate'
                ? 'Inactivar cliente'
                : 'Reactivar cliente'}
          </DialogTitle>

          <DialogContent dividers>
            <Stack spacing={2.5}>

              {actionError && (
                <Alert severity="error">
                  {actionError}
                </Alert>
              )}

              {clientAction === 'edit' ? (
                <>
                  <TextField
                    label="Nombre completo"
                    value={editForm.name}
                    onChange={(event) =>
                      setEditForm({
                        ...editForm,
                        name: event.target.value
                      })
                    }
                    inputProps={{
                      minLength: 3,
                      maxLength: 150
                    }}
                    required
                    fullWidth
                    disabled={saving}
                  />

                  <TextField
                    label="Correo electrónico"
                    type="email"
                    value={editForm.email}
                    onChange={(event) =>
                      setEditForm({
                        ...editForm,
                        email: event.target.value
                      })
                    }
                    inputProps={{
                      maxLength: 160
                    }}
                    required
                    fullWidth
                    disabled={saving}
                  />

                  <TextField
                    label="Teléfono"
                    value={editForm.phone}
                    onChange={(event) =>
                      setEditForm({
                        ...editForm,
                        phone: event.target.value
                          .replace(/\D/g, '')
                          .slice(0, 10)
                      })
                    }
                    inputProps={{
                      pattern: '[0-9]{10}',
                      maxLength: 10,
                      inputMode: 'numeric'
                    }}
                    required
                    fullWidth
                    disabled={saving}
                  />

                  <TextField
                    label="Domicilio de entrega"
                    value={editForm.address}
                    onChange={(event) =>
                      setEditForm({
                        ...editForm,
                        address: event.target.value
                      })
                    }
                    inputProps={{
                      minLength: 5,
                      maxLength: 250
                    }}
                    multiline
                    rows={3}
                    required
                    fullWidth
                    disabled={saving}
                  />
                </>
              ) : (
                <>
                  <Typography>
                    Cliente: {actionClient?.name}
                  </Typography>

                  <Typography color="text.secondary">
                    Identificador: {actionClient?.id}
                  </Typography>

                  <Typography color="text.secondary">
                    {actionClient?.email}
                  </Typography>

                  {clientAction === 'deactivate' ? (
                    <Alert severity="warning">
                      El cliente y su cuenta de acceso serán
                      inactivados. Su información e historial
                      permanecerán registrados.
                    </Alert>
                  ) : (
                    <Alert severity="info">
                      El cliente volverá a estar disponible
                      para nuevas reservaciones. Su cuenta de
                      acceso no se reactivará automáticamente.
                    </Alert>
                  )}
                </>
              )}

            </Stack>
          </DialogContent>

          <DialogActions sx={{ p: 2.5 }}>
            <Button
              onClick={closeClientAction}
              disabled={saving}
            >
              Volver
            </Button>

            <Button
              type="submit"
              variant="contained"
              disabled={saving}
              color={
                clientAction === 'deactivate'
                  ? 'error'
                  : 'success'
              }
            >
              {saving
                ? 'Procesando...'
                : clientAction === 'edit'
                  ? 'Guardar cambios'
                  : clientAction === 'deactivate'
                    ? 'Confirmar inactivación'
                    : 'Confirmar reactivación'}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>

      {/* ADMINISTRACIÓN DE ACCESO DEL CLIENTE */}
      <Dialog
        open={Boolean(accessAction)}
        onClose={closeAccessAction}
        disableEscapeKeyDown={accessSaving}
        fullWidth
        maxWidth="sm"
        PaperProps={{ sx: { borderRadius: 4, bgcolor: '#FFFFFF' } }}
      >
        <DialogTitle sx={{ fontFamily: 'Georgia, serif', color: '#343B32' }}>
          {accessAction === 'enable'
            ? 'Habilitar acceso del cliente'
            : 'Restablecer contraseña'}
        </DialogTitle>
        <DialogContent dividers>
          <Stack spacing={2.5}>
            <Typography fontWeight={600}>
              Cliente: {accessClient?.name}
            </Typography>
            <Typography color="text.secondary">
              Identificador: {accessClient?.id}
            </Typography>
            <Typography color="text.secondary">
              {accessClient?.email}
            </Typography>
            {accessError && <Alert severity="error">{accessError}</Alert>}
            {accessSuccess ? (
              <>
                <Alert severity="success">{accessSuccess}</Alert>
                {temporaryPassword && (
                  <>
                    <TextField
                      label="Contraseña temporal"
                      value={temporaryPassword}
                      fullWidth
                      autoComplete="off"
                      InputProps={{ readOnly: true }}
                    />
                    <Alert severity="warning">
                      Guarda esta contraseña antes de cerrar la ventana.
                      Compártela únicamente con el cliente mediante un canal seguro.
                      Deberá cambiarla al iniciar sesión.
                    </Alert>
                  </>
                )}
              </>
            ) : accessAction === 'enable' ? (
              <Alert severity="info">
                Se habilitará la cuenta de acceso asociada a este cliente.
                No se modificará su contraseña.
              </Alert>
            ) : (
              <Alert severity="warning">
                Se generará una nueva contraseña temporal.
                La contraseña anterior dejará de funcionar y las sesiones
                anteriores serán invalidadas. Verifica la identidad del cliente
                antes de restablecer su contraseña.
              </Alert>
            )}
            {accessSaving && (
              <Stack alignItems="center">
                <CircularProgress size={28} />
                <Typography variant="body2" sx={{ mt: 1 }}>
                  Procesando operación...
                </Typography>
              </Stack>
            )}
          </Stack>
        </DialogContent>
        <DialogActions sx={{ p: 2.5 }}>
          <Button onClick={closeAccessAction} disabled={accessSaving}>
            {accessSuccess ? 'Cerrar' : 'Cancelar'}
          </Button>
          {!accessSuccess && (
            <Button
              variant="contained"
              disabled={accessSaving}
              onClick={handleAccessAction}
              sx={{ bgcolor: '#68745B', '&:hover': { bgcolor: '#59634B' } }}
            >
              {accessSaving
                ? 'Procesando...'
                : accessAction === 'enable'
                  ? 'Confirmar habilitación'
                  : 'Confirmar restablecimiento'}
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  );
}

// ==============================|| COMPONENTES AUXILIARES ||============================== //

function ClientDetail({ icon, label, value }) {
  const detailIcons = {
    hash: BadgeOutlinedIcon,
    user: PersonOutlineIcon,
    mail: EmailOutlinedIcon,
    phone: PhoneOutlinedIcon,
    'map-pin': PlaceOutlinedIcon
  };

  const DetailIcon = detailIcons[icon] || PersonOutlineIcon;

  return (
    <Stack
      direction="row"
      spacing={1.5}
      alignItems="flex-start"
      sx={{ minWidth: 0 }}
    >
      <Box
        sx={{
          width: 36,
          height: 36,
          borderRadius: 2,
          bgcolor: '#F1F4EE',
          color: '#526047',
          display: 'grid',
          placeItems: 'center',
          flexShrink: 0
        }}
      >
        <DetailIcon sx={{ fontSize: 19 }} />
      </Box>

      <Box sx={{ minWidth: 0 }}>
        <Typography
          variant="caption"
          sx={{
            color: '#7A8277',
            display: 'block',
            mb: 0.4
          }}
        >
          {label}
        </Typography>

        <Typography
          variant="body2"
          sx={{
            color: '#343B32',
            fontWeight: 500,
            overflowWrap: 'anywhere'
          }}
        >
          {value || 'No disponible'}
        </Typography>
      </Box>
    </Stack>
  );
}

function AlertMessage() {
  return (
    <Box
      sx={{
        bgcolor: '#F8F6F0',
        borderRadius: 2,
        p: 2
      }}
    >
      <Typography variant="body2" color="text.secondary">
        Esta información corresponde a los datos registrados en el directorio
        del estudio.
      </Typography>
    </Box>
  );
}
