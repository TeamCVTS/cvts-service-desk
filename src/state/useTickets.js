import { useCallback, useEffect, useState } from "react";

const TICKET_STORAGE_KEY = "cvts-service-desk-tickets";

const ticketExamples = [
  {
    title: "Unable to connect to the company VPN",
    requester: "Olivia Rhye",
    organization: "Northstar Health",
    agent: "Jordan Davis",
    group: "Support",
    priority: "High",
    status: "Open",
    due: "Today, 2:30 PM",
    comments: 4,
    channel: "portal",
    color: "bg-blue-500",
  },
  {
    title: "Request access to the finance shared drive",
    requester: "Phoenix Baker",
    organization: "CVTS Finance",
    agent: "Morgan Chen",
    group: "Sales",
    priority: "Normal",
    status: "Pending",
    due: "Tomorrow, 10:00 AM",
    comments: 2,
    channel: "email",
    color: "bg-teal-500",
  },
  {
    title: "Laptop running slowly after latest update",
    requester: "Lana Steiner",
    organization: "Brightpath Logistics",
    agent: "Avery Patel",
    group: "Support",
    priority: "Low",
    status: "Open",
    due: "May 14, 4:00 PM",
    comments: 1,
    channel: "portal",
    color: "bg-violet-500",
  },
  {
    title: "New starter equipment setup - Marcus Lee",
    requester: "Demi Wilkinson",
    organization: "CVTS Human Resources",
    agent: "Riley Thompson",
    group: "Logistics",
    priority: "Normal",
    status: "New",
    due: "May 15, 9:00 AM",
    comments: 3,
    channel: "phone",
    color: "bg-amber-500",
  },
  {
    title: "Monitor not detected by docking station",
    requester: "Candice Wu",
    organization: "Northstar Health",
    agent: "Jordan Davis",
    group: "Support",
    priority: "High",
    status: "Waiting on Customer",
    due: "Today, 5:15 PM",
    comments: 6,
    channel: "email",
    color: "bg-rose-500",
  },
  {
    title: "Install approved project management software",
    requester: "Natali Craig",
    organization: "CVTS Operations",
    agent: "Morgan Chen",
    group: "Sales",
    priority: "Normal",
    status: "Open",
    due: "May 16, 1:00 PM",
    comments: 2,
    channel: "portal",
    color: "bg-emerald-500",
  },
  {
    title: "Email delivery delayed for external recipients",
    requester: "Drew Cano",
    organization: "Brightpath Logistics",
    agent: "Avery Patel",
    group: "Support",
    priority: "Urgent",
    status: "In Progress",
    due: "Today, 12:00 PM",
    comments: 8,
    channel: "email",
    color: "bg-orange-500",
  },
  {
    title: "Request a replacement security key",
    requester: "Andi Lane",
    organization: "CVTS Finance",
    agent: "Unassigned",
    group: "Refunds",
    priority: "Normal",
    status: "New",
    due: "May 18, 11:30 AM",
    comments: 0,
    channel: "portal",
    color: "bg-indigo-500",
  },
  {
    title: "Shared printer showing as offline",
    requester: "Kate Morrison",
    organization: "Northstar Health",
    agent: "Riley Thompson",
    group: "Support",
    priority: "Low",
    status: "Waiting on Third Party",
    due: "May 17, 3:00 PM",
    comments: 5,
    channel: "phone",
    color: "bg-fuchsia-500",
  },
  {
    title: "Set up access to the onboarding portal",
    requester: "Lindsay Walton",
    organization: "CVTS Human Resources",
    agent: "Jordan Davis",
    group: "Logistics",
    priority: "Normal",
    status: "Resolved",
    due: "May 13, 9:30 AM",
    comments: 3,
    channel: "portal",
    color: "bg-cyan-600",
  },
];

const tickets = Array.from({ length: 98 }, (_, index) => {
  const example = ticketExamples[index % ticketExamples.length];
  return {
    ...example,
    id: `#${1048 - index}`,
    created:
      index === 0 ? "Created 12 min ago" : `Created ${index + 1} hours ago`,
  };
});

function loadTickets() {
  try {
    const savedTickets = window.localStorage.getItem(TICKET_STORAGE_KEY);
    if (!savedTickets) return tickets;

    const parsedTickets = JSON.parse(savedTickets);
    if (!Array.isArray(parsedTickets)) {
      throw new Error("Saved ticket data must be an array.");
    }
    return parsedTickets;
  } catch (error) {
    console.error("Unable to load saved tickets from browser storage.", error);
    return tickets;
  }
}

export function useTickets(actorName) {
  const [ticketData, setTicketData] = useState(loadTickets);

  useEffect(() => {
    try {
      window.localStorage.setItem(
        TICKET_STORAGE_KEY,
        JSON.stringify(ticketData),
      );
    } catch (error) {
      console.error("Unable to save tickets to browser storage.", error);
    }
  }, [ticketData]);

  const updateTicket = useCallback(
    (id, key, value) => {
      setTicketData((current) =>
        current.map((ticket) =>
          ticket.id === id
            ? key === "agent" && ticket.agent !== value
              ? {
                  ...ticket,
                  agent: value,
                  timeline: [
                    ...(ticket.timeline ?? []),
                    {
                      id: `assignment-${Date.now()}`,
                      kind: "system",
                      text: `${actorName} assigned this ticket from ${ticket.agent} to ${value}.`,
                      time: new Date().toLocaleString(),
                    },
                  ],
                }
              : { ...ticket, [key]: value }
            : ticket,
        ),
      );
    },
    [actorName],
  );

  const createTicket = useCallback(({ title, requester }) => {
    const nextTicket = {
      ...ticketExamples[0],
      id: `#${1048 + ticketData.length}`,
      title,
      requester,
      organization: "CVTS",
      agent: "Unassigned",
      status: "New",
      created: "Created just now",
      comments: 0,
      color: "bg-sky-500",
    };
    setTicketData((current) => [nextTicket, ...current]);
  }, [ticketData.length]);

  const submitPortalTicket = useCallback(
    (values) => {
      const nextTicket = {
        ...ticketExamples[0],
        id: `#${1048 + ticketData.length}`,
        title: values.title,
        requester: "Olivia Rhye",
        organization: "Northstar Health",
        agent: "Unassigned",
        group: "Support",
        priority: values.priority,
        status: "New",
        due: "Awaiting triage",
        comments: 0,
        channel: "portal",
        color: "bg-sky-500",
        created: "Created just now",
        updated: "Just now",
        type: values.type,
        service: values.service,
        description: values.description,
        attachment: values.attachment,
        publicUpdates: [
          {
            author: "Olivia Rhye",
            text: values.description,
            time: "Just now",
            attachment: values.attachment,
          },
          {
            author: "CVTS Service Desk",
            text: "Your request has been received and routed to the triage team.",
            time: "Just now",
          },
        ],
      };
      setTicketData((current) => [nextTicket, ...current]);
      return nextTicket;
    },
    [ticketData.length],
  );

  const updatePortalTicket = useCallback((ticket, message, attachment = "") => {
    setTicketData((current) =>
      current.map((existing) =>
        existing.id === ticket.id
          ? {
              ...existing,
              status: ticket.status ?? existing.status,
              publicUpdates: [
                ...(existing.publicUpdates ?? []),
                {
                  author: "Olivia Rhye",
                  text: message,
                  time: "Just now",
                  attachment,
                },
              ],
              updated: "Just now",
            }
          : existing,
      ),
    );
  }, []);

  return {
    ticketData,
    updateTicket,
    createTicket,
    submitPortalTicket,
    updatePortalTicket,
  };
}